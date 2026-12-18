"""Keep superseded documentary generators on the single canonical publication."""
from pathlib import Path
import subprocess, sys

def redirect_if_consolidated():
    root = Path(__file__).resolve().parent
    if not (root / 'documentation-canonical.json').exists():
        return False
    subprocess.run([sys.executable, str(root / 'consolidate_documentation.py')], check=True)
    return True
