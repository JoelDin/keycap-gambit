import sys

try:
    import curses  # noqa: F401
except ImportError:  # Windows without windows-curses
    sys.exit("keycap-gambit needs curses. On Windows run: pip install windows-curses")

from .app import main

sys.exit(main())
