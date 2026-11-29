"""Allow ``python -m pf_builder``."""
import sys

from .cli import main

sys.exit(main())
