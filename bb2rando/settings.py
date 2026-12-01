"""Randomizer settings and the shareable settings code.

Code format:  <Grad>-L<0|1|2>-S<0|1>W<0|1>T<0|1>[F1][E<Lv>][R1]-<Seed>
Example:      M-L0-S1W1T1-20261129      (L: 0 aus, 1 an, 2 selten; F1 = Regionalformen; E60 = ab Lv 60 nur voll entwickelt;
                                          R1 = Sonderbonbons im Pokémarkt)
"""
import random
import re
from dataclasses import dataclass

# Randomize-Grad -> allowed deviation of base stat total (None = anything goes)
GRADES = {
    'leicht': 0.10,
    'mittel': 0.30,
    'schwer': None,
}
GRADE_LETTER = {'leicht': 'L', 'mittel': 'M', 'schwer': 'S'}
LETTER_GRADE = {v: k for k, v in GRADE_LETTER.items()}
GRADE_LABEL = {'leicht': 'Leicht', 'mittel': 'Mittel', 'schwer': 'Schwer'}

MAX_SEED = 2 ** 31 - 1
_CODE_RE = re.compile(r'^([LMS])-L([012])-S([01])W([01])T([01])(?:F([01]))?(?:E(\d{1,3}))?(?:R([01]))?-(\d{1,10})$')


class SettingsError(ValueError):
    pass


@dataclass
class Settings:
    grade: str = 'leicht'
    legendaries: bool = False
    starters: bool = True
    wild: bool = True
    trainers: bool = True
    seed: int = 0
    rare_candy: bool = False
    rare_legendaries: bool = False      # "selten": only a few legendaries on rare wild slots
    regional_forms: bool = False        # Alola/Galar/Hisui/Paldea forms in the pool
    final_level: int = 0                # from this level on only fully evolved Pokémon (0 = off)

    @property
    def legendary_mode(self):
        return 'selten' if self.rare_legendaries else ('an' if self.legendaries else 'aus')

    def __post_init__(self):
        if self.grade not in GRADES:
            raise SettingsError(f"Unbekannter Grad: {self.grade}")
        if self.legendaries and self.rare_legendaries:
            raise SettingsError("Legendäre können nicht gleichzeitig 'an' und 'selten' sein.")
        if not (self.final_level == 0 or 2 <= self.final_level <= 100):
            raise SettingsError("Level für 'nur voll entwickelt' muss zwischen 2 und 100 liegen.")
        if not 0 <= self.seed <= MAX_SEED:
            raise SettingsError(f"Seed muss zwischen 0 und {MAX_SEED} liegen.")

    @property
    def tolerance(self):
        return GRADES[self.grade]

    def code(self):
        b = lambda x: '1' if x else '0'
        leg = '2' if self.rare_legendaries else b(self.legendaries)
        return (f"{GRADE_LETTER[self.grade]}-L{leg}-"
                f"S{b(self.starters)}W{b(self.wild)}T{b(self.trainers)}"
                f"{'F1' if self.regional_forms else ''}{f'E{self.final_level}' if self.final_level else ''}"
                f"{'R1' if self.rare_candy else ''}-{self.seed}")

    @classmethod
    def from_code(cls, code):
        m = _CODE_RE.match(code.strip().upper())
        if not m:
            raise SettingsError("Ungültiger Settings-Code (Beispiel: M-L0-S1W1T1-20261129).")
        g, leg, s, w, t, f, e, r, seed = m.groups()
        return cls(grade=LETTER_GRADE[g], legendaries=leg == '1', rare_legendaries=leg == '2', starters=s == '1',
                   wild=w == '1', trainers=t == '1', seed=int(seed), rare_candy=r == '1',
                   regional_forms=f == '1', final_level=int(e) if e else 0)


def random_seed():
    return random.SystemRandom().randrange(MAX_SEED + 1)
