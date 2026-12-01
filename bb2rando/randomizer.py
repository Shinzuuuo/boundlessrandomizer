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


def tm_power_cap(level):
    """Strongest TM move a trainer Pokémon may get at this level (no Lv5 Earthquake)."""
    return 40 + 2 * level


def choose_moves(learnset, level, ptypes, movedata, movenames, tm_moves=(), stats=None):
    """Up to 3 strong damaging moves (type variety) + 1 status move.

    Candidates: level-up moves up to `level`. In TM mode (`stats` = (atk, spa) given)
    also compatible TM moves - damaging ones only up to tm_power_cap(level) - and
    damaging moves are weighted by the matching attack stat.
    """
    tm_mode = stats is not None
    avail, from_tm = [], set()
    for mv, lv in learnset:
        if lv <= level and mv not in avail and mv < len(movedata) and movenames[mv] not in data.BAD_MOVES:
            avail.append(mv)
    for mv in tm_moves:
        if mv in avail or not 0 < mv < len(movedata) or movenames[mv] in data.BAD_MOVES \
                or movenames[mv] in data.BAD_TM_MOVES:
            continue
        if movedata[mv][2] != 0 and movedata[mv][3] > tm_power_cap(level):
            continue
        avail.append(mv)
        from_tm.add(mv)
    if not avail:
        avail = [learnset[0][0]] if learnset else [33]   # Tackle

    def score(mv):
        sc = move_score(movedata[mv], ptypes)
        if tm_mode and sc > 0:
            atk, spa = stats
            best = max(atk, spa, 1)
            sc *= (atk if movedata[mv][2] == 1 else spa) / best
        return sc

    damaging = sorted([m for m in avail if score(m) > 0], key=score, reverse=True)
    top = score(damaging[0]) if damaging else 0
    if damaging:                                       # drop weak leftovers (e.g. Water Gun at Lv50)
        strong = [m for m in damaging if score(m) >= top * 0.5]
        damaging = strong + [m for m in damaging if m not in strong]
    status = [m for m in avail if score(m) < 0]
    if tm_mode:
        # keep the level-up status moves; without any, take the best useful status TM
        learned = [m for m in status if m not in from_tm]
        preferred = [m for name in data.GOOD_TM_STATUS for m in status
                     if m in from_tm and movenames[m] == name]
        status = learned or preferred[:1]

    chosen, types_seen = [], set()
    tm_used = [False]

    def take(m):                                       # at most one TM move per Pokémon
        if m in from_tm:
            if tm_used[0]:
                return False
            tm_used[0] = True
        chosen.append(m)
        return True

    for m in damaging:
        if len(chosen) >= 3 or score(m) < top * 0.5:
            break
        if movedata[m][0] in types_seen and len(damaging) > 4:
            continue
        if take(m):
            types_seen.add(movedata[m][0])
    for m in damaging:
        if len(chosen) >= 3:
            break
        if m not in chosen:
            take(m)
    if status:
        take(status[-1])                               # most recently learned status move
    for m in damaging + status:
        if len(chosen) >= 4:
            break
        if m not in chosen:
            take(m)
    chosen = chosen[:4]
    return chosen + [0] * (4 - len(chosen))


# ---------------------------------------------------------------- checks
def check_rom(rom):
    """Return a list of warnings (empty = this is exactly the supported ROM)."""
    warnings = []
    if rom.game_code != data.SUPPORTED_GAME_CODE:
        raise RomError(f"Das ist keine Boundless-Black-2-ROM (Spielcode {rom.game_code}, "
                       f"erwartet {data.SUPPORTED_GAME_CODE}).")
    if rom.md5() != data.SUPPORTED_MD5:
        warnings.append("Die ROM ist nicht genau Boundless Black 2 v1.0.4 (MD5 weicht ab). "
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
        self.tm_table = []
        if self.s.tm_moves:
            arm9, ram = rom.read_arm9()
            o = data.TM_TABLE_RAM - ram
            table = list(struct.unpack_from(f'<{data.TM_COUNT}H', arm9, o)) if 0 <= o < len(arm9) else []
            if table and all(0 < m < len(self.movedata) for m in table):
                self.tm_table = table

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
            f"Trainer mit TM-Attacken: {'ON' if s.tm_moves else 'OFF'}"
            + ("" if not s.tm_moves or self.tm_table else " (TM-Tabelle nicht gefunden – nur Level-up-Attacken)"),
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
        if self.s.tolerance is None:
            candidates = self.pool
        else:
            evos = parse_evolutions(rom.narc(data.EVOLUTIONS).all())
            targets = {t for v in evos.values() for t in v}
            pset = set(self.pool)
            candidates = [sp for sp in self.pool if sp not in targets
                          and any(evos.get(t) for t in evos[sp] if t in pset)] or self.pool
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
            area_map, slots = {}, {}
            for season in range(len(blob) // data.ENCOUNTER_BLOCK):
                for j in range(data.ENCOUNTER_SLOTS):
                    o = season * data.ENCOUNTER_BLOCK + 8 + j * 4
                    sp = struct.unpack_from('<H', blob, o)[0] & 0x7FF
                    if sp == 0:
                        continue
                    if sp not in area_map:
                        area_map[sp] = pick_species(self.rng, self.pool, self.personal, sp,
                                                    self.s.tolerance, exclude=set(area_map.values()))
                    slots.setdefault(sp, []).append((o, j))
            note = ''
            if self.s.rare_legendaries and area_map and self.rng.random() < data.RARE_LEGENDARY_CHANCE:
                rare_only = [sp for sp in area_map if all(is_rare_slot(j) for _, j in slots[sp])]
                free = [sp for sp in legendaries if sp not in used_legendaries]
                if rare_only and free:
                    target, legend = self.rng.choice(rare_only), self.rng.choice(free)
                    area_map[target] = legend
                    used_legendaries.add(legend)
                    note = f"  [Legendär: {self.names[legend]}]"
            for sp, positions in slots.items():
                for o, _ in positions:
                    struct.pack_into('<H', blob, o, area_map[sp])   # form 0, levels untouched
            en.put(k, bytes(blob))
            if area_map:
                self.log.append(f"  Tabelle {k:3d}: " + ", ".join(
                    f"{self.names[a]}->{self.names[b]}" for a, b in area_map.items()) + note)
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
                sp = struct.unpack_from('<H', blob, o + 4)[0]
                new = pick_species(self.rng, self.pool, self.personal, sp, self.s.tolerance)
                struct.pack_into('<HH', blob, o + 4, new, 0)
                if flags & 1:
                    mo = o + 8 + (2 if flags & 2 else 0)
                    tms = [m for i, m in enumerate(self.tm_table)
                           if self.personal[new][data.TM_BITS_OFFSET + i // 8] >> (i % 8) & 1]
                    mv = choose_moves(self.learnsets[new], lv,
                                      (self.personal[new][6], self.personal[new][7]),
                                      self.movedata, self.movenames, tms,
                                      stats=(self.personal[new][1], self.personal[new][4]) if self.s.tm_moves else None)
                    struct.pack_into('<4H', blob, mo, *mv)
                team.append(f"{self.names[new]} Lv{lv}")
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
