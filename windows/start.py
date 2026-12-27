"""PyInstaller GUI entry. Include only the existing KM desktop."""
import sys
from kmtoolkit.desktop import run

if __name__ == "__main__":
    sys.exit(run("--smoke-test" in sys.argv))
