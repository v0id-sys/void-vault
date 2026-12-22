"""Install a short launcher without replacing any existing command."""
from pathlib import Path

SCRIPT = b"""#!/usr/bin/env python3
import runpy
from pathlib import Path
runpy.run_path(str(Path.home() / "Documents/bin/voidonline"), run_name="__main__")
"""

def ensure_shortcut(home):
    folder = Path(home).parent / "bin"
    dest = folder / "v0"
    if not (folder / "voidonline").is_file() or dest.is_symlink():
        return False
    try:
        try:
            with dest.open("xb") as script:
                script.write(SCRIPT)
        except FileExistsError:
            if not dest.is_file() or dest.stat().st_size != len(SCRIPT) or dest.read_bytes() != SCRIPT:
                return False
        dest.chmod(0o755)
        return True
    except OSError:
        return False
