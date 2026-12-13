"""Run the release build in Edge with real services and a disposable database schema."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from uuid import uuid4

from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from backend import db

def main():
    for port in (3000,8000):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1",port))
    powershell=shutil.which("pwsh") or "powershell"
    subprocess.run(["docker","compose","up","-d","--wait","--pull","never","db"],check=True)
    schema="browser_"+uuid4().hex
    with tempfile.TemporaryDirectory() as temp, db.connect() as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        dsn=make_conninfo(db.DSN,options=f"-c search_path={schema},public")
        # Start with one real OCR executable failure. The browser check restores
        # this disposable test launcher before clicking Retry.
        wrapper=Path(temp)/"recognize.cmd"
        actual=os.getenv("TESSERACT_CMD") or shutil.which("tesseract") or str(Path(os.environ["ProgramFiles"])/"Tesseract-OCR/tesseract.exe")
        env={**os.environ,"DATABASE_URL":dsn,"INFRAME_DATA":str(Path(temp)/"media"),
             "TESSERACT_CMD":str(wrapper),"INFRAME_TEST_OCR":actual}
        try:
            proc=subprocess.Popen([powershell,"-NoProfile","-File","scripts/start.ps1"],env=env)
            try:
                for _ in range(120):
                    if proc.poll() is not None:
                        raise RuntimeError("Release launcher exited early")
                    try:
                        with urlopen("http://127.0.0.1:8000/videos",timeout=1) as response:
                            assert response.read()==b"[]"
                        with urlopen("http://127.0.0.1:3000",timeout=1):break
                    except OSError:time.sleep(.5)
                else:raise RuntimeError("Release servers did not become ready")
                subprocess.run(["node","tests/browser/release.cjs",*sys.argv[1:]],env=env,check=True,timeout=900)
            finally:
                if proc.poll() is None:
                    subprocess.run([powershell,"-NoProfile","-File","scripts/stop.ps1","-KeepDatabase"],check=True)
                    proc.wait(timeout=90)
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

if __name__=="__main__":
    os.chdir(ROOT)
    main()
