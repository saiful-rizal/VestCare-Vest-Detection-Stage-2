from pathlib import Path


_PROJECT_ROOT = Path(__file__).resolve().parent
__path__ = [
    str(
        _PROJECT_ROOT
        / "integrasi_dan_demonstrasi"
        / "vestcare_web"
    )
]
