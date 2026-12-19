"""sshw package — see ./sshw.py for the CLI entry point."""
import os
import sys

# filters.py lives at the repo root (user-editable config); make the root
# importable however sshw is invoked: ./sshw.py, python3 -m sshw, or import.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
