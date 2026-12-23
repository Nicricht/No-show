"""Aislamiento de la demostración pública, no autenticación clínica."""
from pathlib import Path
from threading import Lock
from secrets import token_hex
import re
import sqlite3
from .db import connection, config, REFERENCIA
from .service import DomainError

COOKIE = "noshow_demo"
TOKEN = re.compile(r"[0-9a-f]{48}")

class DemoSessions:
    def __init__(self, seed, directory, limit=256):
        self.seed = Path(seed)
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.limit = limit
        self.lock = Lock()

    def validate_seed(self):
        with connection(self.seed) as con:
            if not config(con, "paquete_sha256") or config(con, "reloj") != REFERENCIA:
                raise RuntimeError("La semilla debe estar importada en la fecha de referencia.")
            if con.execute("SELECT count(*) FROM evento_cita").fetchone()[0] or con.execute("SELECT count(*) FROM oferta").fetchone()[0]:
                raise RuntimeError("La semilla no puede contener operaciones de la demo.")

    def existing(self, token):
        if not token or not TOKEN.fullmatch(token):
            return None
        path = self.directory / (token + ".sqlite3")
        return path if path.is_file() else None

    def new(self):
        # Un proceso Uvicorn; la copia se termina antes de entregar el identificador.
        with self.lock:
            if sum(1 for _ in self.directory.glob("*.sqlite3")) >= self.limit:
                raise DomainError("Capacidad de demostraciones alcanzada. Intente después de un reinicio del servicio.", 503)
            token = token_hex(24)
            path = self.directory / (token + ".sqlite3")
            with path.open("xb"):
                pass
            try:
                src = sqlite3.connect(self.seed)
                try:
                    dst = sqlite3.connect(path)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                finally:
                    src.close()
            except BaseException:
                path.unlink(missing_ok=True)
                raise
            return token, path
