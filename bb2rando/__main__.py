"""Entry point: no arguments -> window, with arguments -> command line."""
import argparse
import os
import sys

from .settings import GRADES, Settings, SettingsError, random_seed


def cli(argv):
    ap = argparse.ArgumentParser(prog='bb2rando', description='Boundless Black 2 Randomizer')
    ap.add_argument('rom', help='Boundless Black 2 v1.0.4 (.nds)')
    ap.add_argument('out', nargs='?', help='Ausgabe-ROM (Standard: <rom>_randomized.nds)')
    ap.add_argument('--code', help='Settings-Code, z. B. M-L0-S1W1T1-20261129 (überschreibt alles andere)')
    ap.add_argument('--grad', choices=list(GRADES), default='leicht')
    ap.add_argument('--legendaries', choices=['aus', 'selten', 'an'], default='aus')
    ap.add_argument('--no-starters', action='store_true')
    ap.add_argument('--no-wild', action='store_true')
    ap.add_argument('--no-trainers', action='store_true')
    ap.add_argument('--regional-forms', action='store_true', help='Regionalformen (Alola, Galar, Hisui, Paldea)')
    ap.add_argument('--final-level', type=int, default=0, help='ab diesem Level nur voll entwickelte Pokémon (0 = aus)')
    ap.add_argument('--rare-candy', action='store_true', help='Sonderbonbons für 10 ₽ im Pokémarkt')
    ap.add_argument('--seed', type=int)
    args = ap.parse_args(argv)

    from .randomizer import randomize_file
    from .rom import RomError
    try:
        if args.code:
            s = Settings.from_code(args.code)
        else:
            s = Settings(grade=args.grad, legendaries=args.legendaries == 'an',
                         rare_legendaries=args.legendaries == 'selten', starters=not args.no_starters,
                         wild=not args.no_wild, trainers=not args.no_trainers, rare_candy=args.rare_candy, regional_forms=args.regional_forms, final_level=args.final_level,
                         seed=random_seed() if args.seed is None else args.seed)
        out = args.out or os.path.splitext(args.rom)[0] + '_randomized.nds'
        warnings, log_path = randomize_file(args.rom, out, s,
                                            progress=lambda f, m: print(f"[{int(f * 100):3d}%] {m}"))
    except (RomError, SettingsError, OSError) as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"Warnung: {w}", file=sys.stderr)
    print(f"Settings-Code: {s.code()}")
    print(f"ROM: {out}\nLog: {log_path}")
    return 0


def main():
    if sys.stdout is None or sys.stderr is None:      # windowed .exe has no console
        sys.stdout = sys.stderr = open(os.devnull, 'w')
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    from .gui import run_gui
    run_gui()


if __name__ == '__main__':
    main()
