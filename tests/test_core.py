import random
import struct

import pytest

from bb2rando.randomizer import choose_moves, parse_learnset, pick_species
from bb2rando.settings import Settings, SettingsError
from bb2rando.text import decode_text, encode_text


# ---------------------------------------------------------------- settings code
@pytest.mark.parametrize('s', [
    Settings(),
    Settings(grade='mittel', legendaries=True, starters=False, wild=True, trainers=False, seed=42),
    Settings(grade='schwer', seed=2 ** 31 - 1),
])
def test_settings_code_roundtrip(s):
    assert Settings.from_code(s.code()) == s


def test_settings_code_format():
    assert Settings(grade='mittel', seed=20261129).code() == 'M-L0-S1W1T1-20261129'
    assert Settings.from_code(' s-l1-s0w1t1-7 ').grade == 'schwer'


@pytest.mark.parametrize('bad', ['', 'X-L0-S1W1T1-1', 'M-L3-S1W1T1-1', 'M-L0-S1W1T1-', 'M-L0-S1W1T1-99999999999'])
def test_settings_code_invalid(bad):
    with pytest.raises(SettingsError):
        Settings.from_code(bad)


def test_settings_validation():
    with pytest.raises(SettingsError):
        Settings(grade='extrem')
    with pytest.raises(SettingsError):
        Settings(seed=-1)


# ---------------------------------------------------------------- text
def test_text_roundtrip():
    lines = ['', 'Bulbasaur', 'Pokémon', 'Type: Null', 'Mr. Rime']
    assert decode_text(encode_text(lines)) == lines


# ---------------------------------------------------------------- species picking
def _personal(bsts):
    # 76-byte records whose first six bytes sum to the given BST
    out = []
    for b in bsts:
        stats = [b // 6] * 6
        stats[0] += b - sum(stats)
        out.append(bytes(stats) + bytes(70))
    return out


def test_pick_species_respects_tolerance():
    bsts = [0] + [200 + 5 * i for i in range(100)]          # species 1..100: BST 200..695
    personal = _personal(bsts)
    pool = list(range(1, 101))
    rng = random.Random(1)
    for _ in range(300):
        old = rng.choice(pool)
        new = pick_species(rng, pool, personal, old, 0.10)
        assert abs(bsts[new] - bsts[old]) <= bsts[old] * 0.10 + 1e-9


def test_pick_species_schwer_can_pick_anything():
    bsts = [0] + [200 + 5 * i for i in range(100)]
    personal = _personal(bsts)
    pool = list(range(1, 101))
    rng = random.Random(2)
    picks = {pick_species(rng, pool, personal, 1, None) for _ in range(2000)}
    assert max(bsts[p] for p in picks) > 600                 # strong Pokémon for a weak slot


def test_pick_species_exclude():
    personal = _personal([0] + [300] * 10)
    pool = list(range(1, 11))
    rng = random.Random(3)
    taken = set()
    for _ in range(10):
        taken.add(pick_species(rng, pool, personal, 1, 0.1, exclude=taken))
    assert taken == set(pool)


def test_pick_species_deterministic():
    personal = _personal([0] + [300 + i for i in range(50)])
    pool = list(range(1, 51))
    a = [pick_species(random.Random(9), pool, personal, 5, 0.3) for _ in range(5)]
    b = [pick_species(random.Random(9), pool, personal, 5, 0.3) for _ in range(5)]
    assert a == b


# ---------------------------------------------------------------- moves
def _move(mtype, cat, power, acc=100):
    return bytes([mtype, 0, cat, power, acc]) + bytes(31)


def test_parse_learnset():
    blob = struct.pack('<6H', 1, 1, 2, 5, 0xFFFF, 0xFFFF)
    assert parse_learnset(blob) == [(1, 1), (2, 5)]


def test_choose_moves_level_limit_and_bad_moves():
    movedata = [_move(0, 0, 0), _move(0, 1, 40), _move(10, 2, 90), _move(0, 0, 0), _move(0, 1, 250), _move(12, 2, 120)]
    names = ['-', 'Tackle', 'Surf', 'Growl', 'Explosion', 'Thunder']
    learnset = [(1, 1), (3, 1), (4, 10), (2, 20), (5, 60)]
    moves = choose_moves(learnset, 30, (10, 10), movedata, names)
    assert 4 not in moves            # Explosion is never chosen
    assert 5 not in moves            # Thunder is learned above level 30
    assert 2 in moves and 3 in moves  # Surf (STAB) and a status move
    assert len(moves) == 4


# ---------------------------------------------------------------- v1.1: rare candy flag / NARC rebuild
def test_old_codes_still_valid_and_unchanged():
    s = Settings.from_code('M-L0-S1W1T1-20261129')
    assert not s.rare_candy
    assert s.code() == 'M-L0-S1W1T1-20261129'


def test_rare_candy_code():
    s = Settings(grade='schwer', rare_candy=True, seed=5)
    assert s.code() == 'S-L0-S1W1T1R1-5'
    assert Settings.from_code(s.code()) == s


def test_narc_roundtrip():
    from bb2rando.rom import build_narc, narc_parts
    btnf = b'BTNF' + struct.pack('<IIHH', 16, 4, 0, 1)
    members = [b'\x04\x00\x11\x00', b'abc', b'', b'\x01\x02\x03\x04\x05']
    blob = build_narc(members, btnf)
    got, got_btnf = narc_parts(blob)
    assert got == members and got_btnf == btnf
    assert build_narc(got, got_btnf) == blob


# ---------------------------------------------------------------- legendaries "selten"
def test_rare_legendaries_code():
    s = Settings(grade='leicht', rare_legendaries=True, seed=9)
    assert s.code() == 'L-L2-S1W1T1-9'
    back = Settings.from_code('L-L2-S1W1T1-9')
    assert back.rare_legendaries and not back.legendaries and back.legendary_mode == 'selten'
    assert Settings.from_code('L-L1-S1W1T1-9').legendary_mode == 'an'


def test_rare_and_on_are_exclusive():
    with pytest.raises(SettingsError):
        Settings(legendaries=True, rare_legendaries=True)


def test_rare_slots():
    from bb2rando.randomizer import is_rare_slot
    assert [is_rare_slot(j) for j in range(12)] == [False] * 8 + [True] * 4      # grass 4/4/1/1 %
    assert [is_rare_slot(j) for j in range(36, 41)] == [False] * 3 + [True] * 2  # surf 4/1 %
    assert is_rare_slot(23) and not is_rare_slot(24) and is_rare_slot(55)



# ---------------------------------------------------------------- regional forms
def test_regional_forms_code():
    s = Settings(regional_forms=True, seed=8)
    assert s.code() == 'L-L0-S1W1T1F1-8'
    assert Settings.from_code(s.code()) == s
    assert Settings.from_code('L-L0-S1W1T1F1R1-8').rare_candy
    assert not Settings.from_code('L-L0-S1W1T1-8').regional_forms


def test_regional_form_table():
    from bb2rando import data
    keys = {(n, f) for n, f, _, _ in data.REGIONAL_FORMS}
    assert len(keys) == len(data.REGIONAL_FORMS) == 57
    assert {r for _, _, r, _ in data.REGIONAL_FORMS} == {'Alola', 'Galar', 'Hisui', 'Paldea'}
    assert all(len(t) == 2 for *_, t in data.REGIONAL_FORMS)


def test_form_view_falls_back_to_base():
    from bb2rando.randomizer import FormView
    personal = [b'base%d' % i for i in range(10)] + [b'form']
    v = FormView(personal, {3 | 1 << 11: 10})
    assert v[3] == b'base3' and v[3 | 1 << 11] == b'form' and v[5 | 2 << 11] == b'base5'


# ---------------------------------------------------------------- only fully evolved from level X
def test_final_level_code():
    s = Settings(final_level=60, regional_forms=True, rare_candy=True, seed=1)
    assert s.code() == 'L-L0-S1W1T1F1E60R1-1'
    assert Settings.from_code(s.code()) == s
    assert Settings.from_code('L-L0-S1W1T1E45-1').final_level == 45
    assert Settings.from_code('L-L0-S1W1T1-1').final_level == 0
    with pytest.raises(SettingsError):
        Settings(final_level=1)
