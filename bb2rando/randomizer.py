"""Core randomizer logic for Pokémon Boundless Black 2."""
import random
import struct

from . import data
from .patches import apply_rare_candy_shop
from .rom import Rom, RomError
from .settings import GRADE_LABEL, Settings
from .text import decode_text


# ---------------------------------------------------------------- helpers
def bst(personal, sp):
    return sum(personal[sp][0:6])


class FormView:
    """Personal data indexed by key = species | form << 11 (falls back to the base species)."""

    def __init__(self, personal, form_index):
        self.personal, self.form_index = personal, form_index

    def index(self, key):
        return self.form_index.get(key, key & 0x7FF)

    def __getitem__(self, key):
        return self.personal[self.index(key)]

    def __len__(self):
        return 1 << 16


def find_regional_forms(names, personal):
    """Map key -> personal index for every regional form whose data looks right."""
    found = {}
    for name, form, _region, types in data.REGIONAL_FORMS:
        if name not in names:
            continue
        sp = names.index(name)
        base = personal[sp]
        off, count = struct.unpack_from('<H', base, 0x1C)[0], base[0x20]
        idx = off + form - 1
        if not (off and form < count and idx < len(personal)):
            continue
        p = personal[idx]
        if len(p) == 76 and sum(p[0:6]) > 0 and (p[6], p[7]) == types:
            found[sp | form << data.FORM_SHIFT] = idx
    return found


def species_pool(names, personal, legendaries):
    pool = []
    for a, b in data.VALID_RANGES:
        for i in range(a, b + 1):
            if not names[i] or sum(personal[i][0:6]) == 0:
                continue
            if not legendaries and names[i] in data.LEGENDARY:
                continue
            pool.append(i)
    return pool


def pick_species(rng, pool, personal, old, tolerance, exclude=()):
    """Pick a replacement for `old`.

    tolerance = allowed relative deviation of the base stat total (e.g. 0.10);
    None means any species from the pool. Widens automatically if fewer than
    6 candidates remain.
    """
    if tolerance is None:
        cands = [s for s in pool if s not in exclude] or pool
        return rng.choice(cands)
    target = bst(personal, old) if 0 < old < len(personal) else 400
    tol = tolerance
    while True:
        cands = [s for s in pool if abs(bst(personal, s) - target) <= target * tol and s not in exclude]
        if len(cands) >= 6 or tol > 1.0:
            break
        tol += 0.05
    if not cands:
        cands = [s for s in pool if s not in exclude] or pool
    return rng.choice(cands)


def is_rare_slot(j):
    """Encounter slot index -> True for the rare slots (grass 4/4/1/1 %, water 4/1 %)."""
    if j < 36:
        return j % 12 >= 8
    return (j - 36) % 5 >= 3


def parse_learnset(blob):
    out = []
    for i in range(0, len(blob) - 3, 4):
        mv, lv = struct.unpack_from('<HH', blob, i)
        if mv == 0xFFFF:
            break
        out.append((mv, lv))
    return out


def parse_evolutions(evo_files):
    evos = {}
    for i, e in enumerate(evo_files):
        evos[i] = [struct.unpack_from('<H', e, k * 6 + 4)[0]
                   for k in range(len(e) // 6) if struct.unpack_from('<H', e, k * 6)[0]]
    return evos


def move_score(m, ptypes):
    mtype, cat, power, acc = m[0], m[2], m[3], m[4]
    if cat == 0 or power == 0:
        return -1
    power = 60 if power == 1 else power          # variable-power moves
    acc = 100 if acc > 100 else acc              # 101 = never misses
    return power * acc / 100 * (1.5 if mtype in ptypes else 1.0)


def choose_moves(learnset, level, ptypes, movedata, movenames):
    """Up to 3 strong damaging moves (type variety) + 1 status move from the level-up learnset."""
    avail = []
    for mv, lv in learnset:
        if lv <= level and mv not in avail and mv < len(movedata) and movenames[mv] not in data.BAD_MOVES:
            avail.append(mv)
    if not avail:
        avail = [learnset[0][0]] if learnset else [33]   # Tackle

    score = lambda mv: move_score(movedata[mv], ptypes)
    damaging = sorted([m for m in avail if score(m) > 0], key=score, reverse=True)
    top = score(damaging[0]) if damaging else 0
    if damaging:                                       # drop weak leftovers (e.g. Water Gun at Lv50)
        strong = [m for m in damaging if score(m) >= top * 0.5]
        damaging = strong + [m for m in damaging if m not in strong]
    status = [m for m in avail if score(m) < 0]

    chosen, types_seen = [], set()
    for m in damaging:
        if len(chosen) >= 3 or score(m) < top * 0.5:
            break
        if movedata[m][0] in types_seen and len(damaging) > 4:
            continue
        chosen.append(m)
        types_seen.add(movedata[m][0])
    for m in damaging:
        if len(chosen) >= 3:
            break
        if m not in chosen:
            chosen.append(m)
    if status:
        chosen.append(status[-1])                      # most recently learned status move
    for m in damaging + status:
        if len(chosen) >= 4:
            break
        if m not in chosen:
            chosen.append(m)
    chosen = chosen[:4]
    return chosen + [0] * (4 - len(chosen))


# ---------------------------------------------------------------- checks
def check_rom(rom):
    """Return a list of warnings (empty = this is exactly the supported ROM)."""
    warnings = []
    if rom.game_code != data.SUPPORTED_GAME_CODE:
        raise RomError(f"Das ist keine Boundless-Black-2-ROM (Spielcode {rom.game_code}, "
                       f"erwartet {data.SUPPORTED_GAME_CODE}).")
    if rom.md5() not in data.SUPPORTED_MD5:
        versions = ", ".join("v" + v for v in data.SUPPORTED_MD5.values())
        warnings.append(f"Die ROM ist keine der geprüften Versionen ({versions}). "
                        "Andere Versionen oder schon randomisierte ROMs können Fehler verursachen.")
    return warnings


# ---------------------------------------------------------------- main
class Randomizer:
    def __init__(self, rom, settings, progress=None):
        self.rom = rom
        self.s = settings
        self.progress = progress or (lambda frac, msg: None)
        self.rng = random.Random(settings.seed)
        self.log = []

    def _load(self):
        rom = self.rom
        text = rom.narc(data.TEXT)
        self.names = decode_text(text.get(data.TEXT_SPECIES))
        self.movenames = decode_text(text.get(data.TEXT_MOVES))
        self.personal = rom.narc(data.PERSONAL).all()
        self.learnsets = [parse_learnset(b) for b in rom.narc(data.LEARNSETS).all()]
        self.movedata = rom.narc(data.MOVES).all()
        self.pool = species_pool(self.names, self.personal, self.s.legendaries)
        self.form_index = {}
        self.pview = self.personal                     # plain list unless regional forms are on
        if self.s.regional_forms:
            self.form_index = find_regional_forms(self.names, self.personal)
            self.pview = FormView(self.personal, self.form_index)
            self.pool += [k for k in self.form_index
                          if self.s.legendaries or self.names[k & 0x7FF] not in data.LEGENDARY]

        self.final_pool = None
        if self.s.final_level:
            evos = parse_evolutions(self.rom.narc(data.EVOLUTIONS).all())
            self.final_pool = [k for k in self.pool if not evos.get(self.form_index.get(k, k & 0x7FF))]

    def pool_for(self, level):
        """Replacement pool for a Pokémon at `level` (only fully evolved ones past the threshold)."""
        if self.final_pool and level >= self.s.final_level:
            return self.final_pool
        return self.pool

    def name(self, key):
        n = self.names[key & 0x7FF]
        if key >> data.FORM_SHIFT:
            region = next((r for nm, f, r, _ in data.REGIONAL_FORMS
                           if nm == n and f == key >> data.FORM_SHIFT), None)
            return f"{n} ({region})" if region else f"{n} (Form {key >> data.FORM_SHIFT})"
        return n

    def run(self):
        s = self.s
        self.progress(0.05, "Lese Spieldaten …")
        self._load()
        self.log += [
            "Boundless Black 2 Randomizer",
            f"Settings-Code: {s.code()}",
            f"Seed: {s.seed}",
            f"Randomize-Grad: {GRADE_LABEL[s.grade]}"
            + ("" if s.tolerance is None else f" (Basiswerte ±{round(s.tolerance * 100)} %)")
            + ("" if s.tolerance is not None else " (jedes Pokémon möglich)"),
            f"Legendäre: {dict(aus='OFF', an='ON', selten='SELTEN (nur wenige, auf seltenen Plätzen)')[s.legendary_mode]}",
            f"Starter: {'ON' if s.starters else 'OFF'} | Wilde Pokémon: {'ON' if s.wild else 'OFF'}"
            f" | Trainer: {'ON' if s.trainers else 'OFF'}",
            f"Sonderbonbons im Pokémarkt (10 ₽): {'ON' if s.rare_candy else 'OFF'}",
            f"Regionalformen: {'ON (' + str(len(self.form_index)) + ' Formen)' if s.regional_forms else 'OFF'}",
            f"Nur voll entwickelte Pokémon ab Lv: {s.final_level if s.final_level else 'OFF'}",
            f"Pokémon-Pool: {len(self.pool)}",
            "Level bleiben unverändert.",
            "",
        ]
        if s.starters:
            self.progress(0.15, "Randomisiere Starter …")
            self.randomize_starters()
        if s.wild:
            self.progress(0.35, "Randomisiere wilde Pokémon …")
            self.randomize_wild()
        if s.trainers:
            self.progress(0.60, "Randomisiere Trainer …")
            self.randomize_trainers()
        if s.rare_candy:
            self.progress(0.80, "Sonderbonbons in den Pokémarkt …")
            self.log += ["== Pokémarkt ==", "  " + apply_rare_candy_shop(self.rom), ""]
        self.progress(0.85, "Fertig randomisiert.")
        return self.log

    # ---- starters ----
    def randomize_starters(self):
        rom, names, personal = self.rom, self.names, self.personal
        base_pool = [k for k in self.pool if k < 0x800]   # starters never use regional forms
        if self.s.tolerance is None:
            candidates = base_pool
        else:
            evos = parse_evolutions(rom.narc(data.EVOLUTIONS).all())
            targets = {t for v in evos.values() for t in v}
            pset = set(base_pool)
            candidates = [sp for sp in base_pool if sp not in targets
                          and any(evos.get(t) for t in evos[sp] if t in pset)] or base_pool
        new = []
        while len(new) < 3:
            sp = self.rng.choice(candidates)
            if sp not in new:
                new.append(sp)
        mapping = dict(zip(data.STARTERS, new))

        scripts = rom.narc(data.SCRIPTS)
        changed = 0
        for idx in data.STARTER_SCRIPTS:
            blob = bytearray(scripts.get(idx))
            for o in range(3, len(blob) - 1):
                v = struct.unpack_from('<H', blob, o)[0]
                if v not in mapping:
                    continue
                prev = bytes(blob[o - 2:o])
                # setvar 0x8025 / push const (08 00) / compare form (57 00 0N)
                if prev in (b'\x25\x80', b'\x08\x00') or (blob[o - 3] == 0x57 and blob[o - 2] == 0 and blob[o - 1] < 8):
                    struct.pack_into('<H', blob, o, mapping[v])
                    changed += 1
            scripts.put(idx, bytes(blob))

        self.log.append("== Starter ==")
        for old, nw in mapping.items():
            self.log.append(f"  {names[old]:<12} -> {names[nw]}")
        self.log.append(f"  ({changed} Skript-Stellen angepasst)")
        self.log.append("  " + self._patch_starter_sprites(new))
        self.log.append("")

    def _patch_starter_sprites(self, new):
        try:
            code = bytearray(self.rom.read_overlay(data.STARTER_OVERLAY))
            pat = struct.pack('<3H', *data.STARTERS)
            if code.count(pat) != 1:
                return "Sprite-Tabelle nicht gefunden – Auswahlbildschirm zeigt alte Sprites."
            struct.pack_into('<3H', code, code.find(pat), *new)
            self.rom.write_overlay(data.STARTER_OVERLAY, code)
            return "Sprites im Auswahlbildschirm angepasst."
        except RomError as e:
            return f"Sprites nicht angepasst: {e}"

    # ---- wild ----
    def randomize_wild(self):
        en = self.rom.narc(data.ENCOUNTERS)
        self.log.append("== Wilde Pokémon (1:1 pro Gebiet) ==")
        legendaries = [sp for a, b in data.VALID_RANGES for sp in range(a, b + 1)
                       if self.names[sp] in data.LEGENDARY and bst(self.personal, sp) > 0]
        used_legendaries = set()
        for k in range(len(en)):
            blob = bytearray(en.get(k))
            area_map, slots, top_level = {}, {}, {}
            for season in range(len(blob) // data.ENCOUNTER_BLOCK):   # highest level per species
                for j in range(data.ENCOUNTER_SLOTS):
                    raw, lo, hi = struct.unpack_from('<HBB', blob, season * data.ENCOUNTER_BLOCK + 8 + j * 4)
                    key = raw if self.s.regional_forms else raw & 0x7FF
                    top_level[key] = max(top_level.get(key, 0), lo, hi)
            for season in range(len(blob) // data.ENCOUNTER_BLOCK):
                for j in range(data.ENCOUNTER_SLOTS):
                    o = season * data.ENCOUNTER_BLOCK + 8 + j * 4
                    raw = struct.unpack_from('<H', blob, o)[0]
                    sp = raw if self.s.regional_forms else raw & 0x7FF
                    if sp & 0x7FF == 0:
                        continue
                    if sp not in area_map:
                        area_map[sp] = pick_species(self.rng, self.pool_for(top_level[sp]), self.pview, sp,
                                                    self.s.tolerance, exclude=set(area_map.values()))
                    slots.setdefault(sp, []).append((o, j))
            note = ''
            if self.s.rare_legendaries and area_map and self.rng.random() < data.RARE_LEGENDARY_CHANCE:
                rare_only = [sp for sp in area_map if all(is_rare_slot(j) for _, j in slots[sp])]
                free = [sp for sp in legendaries if sp not in used_legendaries]
                if rare_only and free:
                    target = self.rng.choice(rare_only)
                    if self.final_pool and top_level[target] >= self.s.final_level:
                        final = set(self.final_pool)
                        free = [x for x in free if x in final] or free
                    legend = self.rng.choice(free)
                    area_map[target] = legend
                    used_legendaries.add(legend)
                    note = f"  [Legendär: {self.names[legend]}]"
            for sp, positions in slots.items():
                for o, _ in positions:
                    struct.pack_into('<H', blob, o, area_map[sp])   # species | form << 11, levels untouched
            en.put(k, bytes(blob))
            if area_map:
                self.log.append(f"  Tabelle {k:3d}: " + ", ".join(
                    f"{self.name(a)}->{self.name(b)}" for a, b in area_map.items()) + note)
        if self.s.rare_legendaries:
            self.log.append(f"  Legendäre (selten) insgesamt: {len(used_legendaries)}")
        self.log.append("")

    # ---- trainers ----
    def randomize_trainers(self):
        td, tp = self.rom.narc(data.TRAINER_DATA), self.rom.narc(data.TRAINER_POKE)
        self.log.append("== Trainer ==")
        for i in range(min(len(td), len(tp))):
            d = td.get(i)
            if len(d) < 4 or d[3] == 0:
                continue
            flags, n = d[0], d[3]
            size = 8 + (2 if flags & 2 else 0) + (8 if flags & 1 else 0)
            blob = bytearray(tp.get(i))
            if len(blob) < n * size:
                continue
            team = []
            for k in range(n):
                o = k * size
                lv = struct.unpack_from('<H', blob, o + 2)[0] & 0xFF
                sp, form = struct.unpack_from('<HH', blob, o + 4)
                if self.s.regional_forms:
                    sp |= (form & 0x1F) << data.FORM_SHIFT
                new = pick_species(self.rng, self.pool_for(lv), self.pview, sp, self.s.tolerance)
                struct.pack_into('<HH', blob, o + 4, new & 0x7FF, new >> data.FORM_SHIFT)
                if flags & 1:
                    mo = o + 8 + (2 if flags & 2 else 0)
                    pidx = self.form_index.get(new, new & 0x7FF)
                    mv = choose_moves(self.learnsets[pidx], lv,
                                      (self.personal[pidx][6], self.personal[pidx][7]),
                                      self.movedata, self.movenames)
                    struct.pack_into('<4H', blob, mo, *mv)
                team.append(f"{self.name(new)} Lv{lv}")
            tp.put(i, bytes(blob))
            self.log.append(f"  #{i:4d}: " + ", ".join(team))


def randomize_file(rom_path, out_path, settings, progress=None, log_path=None):
    """Load, check, randomize and save. Returns (warnings, log_path)."""
    progress = progress or (lambda frac, msg: None)
    progress(0.0, "Lade ROM …")
    rom = Rom(rom_path)
    warnings = check_rom(rom)
    log = Randomizer(rom, settings, progress).run()
    progress(0.9, "Speichere ROM …")
    rom.save(out_path)
    if log_path is None:
        log_path = out_path.rsplit('.', 1)[0] + '_Log.txt'
    with open(log_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(warnings + [""] * bool(warnings) + log) + "\n")
    progress(1.0, "Fertig!")
    return warnings, log_path
