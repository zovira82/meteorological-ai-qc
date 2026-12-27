import os
import sys
from pathlib import Path

# Set resource limits before numpy/sklearn imports, also when pytest is run directly.
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
(root / "tmp").mkdir(exist_ok=True)
for key in ("TEMP", "TMP", "TMPDIR"):
    os.environ[key] = str(root/"tmp")
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

