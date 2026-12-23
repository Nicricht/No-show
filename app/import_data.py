"""Importa un único paquete local sin publicar ni extraer sus archivos."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from datetime import date
import zipfile
from .db import init, connection, config, set_config, instant, db_path
from .service import STATES

PRIORITY = {"Alta": 1, "Media": 2, "Baja": 3}
FILES = {
    "agenda.csv": {"cita_id","fecha_hora","duracion_min","profesional_id","box","especialidad_codigo","tipo_consulta_codigo","paciente_id","tipo_identificador","estado"},
    "lista_espera.csv": {"paciente_id","tipo_identificador","especialidad_codigo","prioridad","fecha_ingreso","centro_id"},
    "centros.csv": {"centro_id","nombre","codigo_deis","region_codigo","comuna_codigo"},
    "historial_asistencia.csv": {"paciente_id","fecha","estado_final"},
}
CATALOGS = {
    "especialidad": "especialidad-subespecialidad_medica_v1.0.0.csv",
    "consulta": "consulta_clinica_v1.0.0.csv",
    "identificador": "tipo_identificador_v1.0.0.csv",
    "region": "region_v1.0.0.csv",
    "comuna": "comuna_v1.0.0.csv",
}

def load_sources(source):
    source = Path(source)
    names = list(FILES) + list(CATALOGS.values()) + ["LEEME.txt"]
    if source.is_file():
        with zipfile.ZipFile(source) as z:
            def read(name):
                found = [n for n in z.namelist() if n.rsplit("/",1)[-1] == name]
                if len(found) != 1: raise ValueError(f"Archivo ausente o ambiguo: {name}")
                if z.getinfo(found[0]).file_size > 10_000_000: raise ValueError("Archivo demasiado grande")
                return z.read(found[0])
            return {name: read(name) for name in names}
    result = {}
    for name in names:
        matches = list(source.rglob(name))
        if len(matches) != 1: raise ValueError(f"Archivo ausente o ambiguo: {name}")
        result[name] = matches[0].read_bytes()
    return result

def read_rows(raw, required, delimiter=","):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=delimiter)
    if not required.issubset(reader.fieldnames or []): raise ValueError(f"Columnas faltantes: {required-set(reader.fieldnames or [])}")
    rows = list(reader)
    for i,r in enumerate(rows,2):
        if None in r or any(r[k] is None or not r[k].strip() for k in required):
            raise ValueError(f"Fila {i}: campos vacíos o inválidos")
    return rows

def import_package(source, path):
    raw = load_sources(source)
    if "CEN-01" not in raw["LEEME.txt"].decode("utf-8-sig"):
        raise ValueError("El LEEME debe identificar CEN-01 como centro de la agenda.")
    fingerprint = hashlib.sha256()
    for name, content in sorted(raw.items()):
        fingerprint.update(name.encode() + b"\0" + content + b"\0")
    digest = fingerprint.hexdigest()
    tables = {n:read_rows(raw[n], cols) for n,cols in FILES.items()}
    catalogs = {}
    for key,name in CATALOGS.items():
        rows = read_rows(raw[name], {"Código","Valor"}, ";")
        catalogs[key] = {r["Código"]:r["Valor"] for r in rows}
        if len(catalogs[key]) != len(rows): raise ValueError("Código duplicado en catálogo")
    init(path)
    with connection(path,write=True) as con:
        previous = config(con,"paquete_sha256")
        if previous:
            if previous != digest: raise ValueError("La base ya contiene otro paquete. Elija una base nueva.")
            return {"estado":"ya_importado", **json.loads(config(con,"conteos"))}
        if con.execute("SELECT count(*) FROM cita").fetchone()[0]:
            raise ValueError("La base contiene citas; use una base vacía.")
        patients = {}
        for row in tables["agenda.csv"] + tables["lista_espera.csv"]:
            pid, kind = row["paciente_id"], row["tipo_identificador"]
            if kind not in catalogs["identificador"] or (pid in patients and patients[pid] != kind):
                raise ValueError("Identidad incompatible: " + pid)
            patients[pid] = kind
        for row in tables["historial_asistencia.csv"]:
            patients.setdefault(row["paciente_id"],None)
        for r in tables["centros.csv"]:
            if r["region_codigo"] not in catalogs["region"] or r["comuna_codigo"] not in catalogs["comuna"]:
                raise ValueError("Código territorial inválido.")
            con.execute("INSERT INTO centro VALUES (?,?,?,?,?)",tuple(r[k] for k in ("centro_id","nombre","codigo_deis","region_codigo","comuna_codigo")))
        con.executemany("INSERT INTO especialidad VALUES (?,?)",catalogs["especialidad"].items())
        con.executemany("INSERT INTO paciente VALUES (?,?)",patients.items())
        for r in tables["agenda.csv"]:
            if r["estado"] not in STATES or r["tipo_consulta_codigo"] not in catalogs["consulta"]:
                raise ValueError("Estado o consulta inválidos")
            franja = con.execute("INSERT INTO franja(centro_id,profesional_id,box,inicio,duracion_min,especialidad_codigo) VALUES ('CEN-01',?,?,?,?,?)",
                (r["profesional_id"],r["box"],instant(r["fecha_hora"]),int(r["duracion_min"]),r["especialidad_codigo"])).lastrowid
            con.execute("INSERT INTO cita VALUES (?,?,?,?,?,NULL)",(r["cita_id"],franja,r["paciente_id"],r["tipo_consulta_codigo"],r["estado"]))
        for i,r in enumerate(tables["lista_espera.csv"],1):
            con.execute("INSERT INTO solicitud_espera VALUES (?,?,?,?,?,?)",(i,r["paciente_id"],r["centro_id"],r["especialidad_codigo"],PRIORITY[r["prioridad"]],date.fromisoformat(r["fecha_ingreso"]).isoformat()))
        for i,r in enumerate(tables["historial_asistencia.csv"],1):
            con.execute("INSERT INTO asistencia_historica VALUES (?,?,?,?)",(i,r["paciente_id"],date.fromisoformat(r["fecha"]).isoformat(),r["estado_final"]))
        counts = {"citas":len(tables["agenda.csv"]),"espera":len(tables["lista_espera.csv"]),"historial":len(tables["historial_asistencia.csv"]),"pacientes":len(patients),"centros":len(tables["centros.csv"])}
        set_config(con,"paquete_sha256",digest)
        set_config(con,"conteos",json.dumps(counts))
        return {"estado":"importado",**counts}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paquete", type=Path, help="ZIP original o carpeta descomprimida")
    parser.add_argument("--db",type=Path,default=db_path())
    args=parser.parse_args()
    print(json.dumps(import_package(args.paquete,args.db),ensure_ascii=False))
