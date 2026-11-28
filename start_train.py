import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"


def main() -> int:
    if VENV_PYTHON.is_file() and os.path.normcase(sys.executable) != os.path.normcase(
        str(VENV_PYTHON)
    ):
        return subprocess.call(
            [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
            cwd=ROOT,
        )

    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from algoritma_yolo.train_cli import main as run_training

    return run_training(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
