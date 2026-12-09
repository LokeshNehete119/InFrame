import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("INFRAME_DATA", ROOT / "data"))
REVISION = "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
MODEL = ROOT / "models" / REVISION
DSN = os.getenv("DATABASE_URL", "postgresql://inframe:inframe@127.0.0.1:55432/inframe")
