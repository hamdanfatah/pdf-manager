"""``python -m pdfm`` opens the GUI; ``python -m pdfm --open <file.pdf>`` opens it with that document
in the reader (used by "Open with"); ``python -m pdfm <operation> ...`` runs the CLI."""
import sys
from pathlib import Path

args = sys.argv[1:]
if args and args[0] == "--open":
    from .gui import main
    sys.exit(main(args[1] if len(args) > 1 else None))
elif len(args) == 1 and args[0].lower().endswith(".pdf") and Path(args[0]).is_file():
    from .gui import main
    sys.exit(main(args[0]))
elif args:
    from .cli import main
    sys.exit(main())
else:
    from .gui import main
    sys.exit(main())
