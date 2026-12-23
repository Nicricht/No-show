from contextlib import contextmanager
from pathlib import Path
import sqlite3
import os
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "no_show.sqlite3"
REFERENCIA = "2026-12-16 12:00:00"

def db_path():
    return Path(os.environ.get("NOSHOW_DB", str(DEFAULT_DB)))

def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=8, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=8000")
    return con

def init(path):
    with connection(path) as con:
        con.executescript((ROOT / "app" / "schema.sql").read_text(encoding="utf-8"))
        # Metadatos técnicos independientes de las nueve entidades del dominio.
        con.execute("CREATE TABLE IF NOT EXISTS configuracion (clave TEXT PRIMARY KEY, valor TEXT NOT NULL) STRICT")
        con.execute("INSERT OR IGNORE INTO configuracion VALUES ('reloj',?)", (REFERENCIA,))

@contextmanager
def connection(path, write=False):
    con = connect(path)
    try:
        con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield con
        if con.in_transaction:
            con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    finally:
        con.close()

def config(con, key, default=None):
    row = con.execute("SELECT valor FROM configuracion WHERE clave=?", (key,)).fetchone()
    return row[0] if row else default

def set_config(con, key, value):
    con.execute("INSERT INTO configuracion VALUES (?,?) ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor", (key,value))

def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is not None or dt.microsecond:
        raise ValueError("Use hora local de Chile sin zona ni fracciones de segundo.")
    return dt.isoformat(sep=" ", timespec="seconds")
