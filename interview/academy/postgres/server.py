"""A throwaway PostgreSQL server for the labs: `with server() as dsn:`. Socket only, removed at the end."""
import contextlib, os, pwd, shutil, subprocess, tempfile
from pathlib import Path

BIN = Path(os.environ.get("PG_BIN", "/usr/lib/postgresql/16/bin"))


@contextlib.contextmanager
def server(port=55433, **conf):
    tmp = Path(tempfile.mkdtemp(prefix="academy-pg-")); root = os.geteuid() == 0
    user = "postgres" if root else pwd.getpwuid(os.geteuid()).pw_name            # the server refuses to run as root
    if root: shutil.chown(tmp, "postgres")
    sh = lambda *a: subprocess.run((["runuser", "-u", "postgres", "--"] if root else []) + [str(x) for x in a], check=True, capture_output=True, cwd="/")
    sh(BIN / "initdb", "-D", tmp / "data", "-A", "trust", "-U", user, "-E", "UTF8", "--locale=C.UTF-8")
    opts = {"listen_addresses": "", "shared_buffers": "256MB", "max_wal_size": "2GB", "autovacuum": "off", **conf}
    sh(BIN / "pg_ctl", "-D", tmp / "data", "-w", "-l", tmp / "log", "-o", f"-p {port} -k {tmp} " + " ".join(f"-c {k}='{v}'" for k, v in opts.items()), "start")
    try: yield f"host={tmp} port={port} user={user} dbname=postgres"
    finally: sh(BIN / "pg_ctl", "-D", tmp / "data", "-m", "immediate", "stop"); shutil.rmtree(tmp)


def write(case, tables=None, **more):
    import json; tables = tables or more
    out = Path(__file__).resolve().parents[1] / "evidence" / case; out.mkdir(parents=True, exist_ok=True)
    (out / "tables.json").write_text(json.dumps({f"{case}:{k}": {"cols": c, "rows": r} for k, (c, r) in tables.items()}, indent=1) + "\n")
    for k, (c, r) in tables.items(): print(case, k, *r, sep="\n   ")
