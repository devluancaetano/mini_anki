import sys
from pathlib import Path

# Permite rodar `python -m unittest` sem configurar PYTHONPATH.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
