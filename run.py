"""Launcher used for the packaged .exe (PyInstaller needs a top-level script)."""
from bb2rando.__main__ import main

if __name__ == '__main__':
    main()
