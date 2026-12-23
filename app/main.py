from contextlib import asynccontextmanager
from datetime import date
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Request, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .db import ROOT, db_path, init, connection, config
from . import service as s

class Clock(BaseModel):
    valor: str

class StateChange(BaseModel):
    estado: str
    estado_esperado: str
    operador: str

class Operator(BaseModel):
    operador: str

class Response(Operator):
    respuesta: str

def create_app(path=None):
    path=Path(path) if path else db_path()
    @asynccontextmanager
    async def lifespan(app):
        init(path)
        yield
    api=FastAPI(title="No-Show — agenda ambulatoria",version="1.0.0",lifespan=lifespan)

    @api.exception_handler(s.DomainError)
    async def domain_error(request:Request,exc:s.DomainError):
        return JSONResponse(status_code=exc.status,content={"detail":str(exc)})
    @api.exception_handler(ValueError)
    async def value_error(request:Request,exc:ValueError):
        return JSONResponse(status_code=422,content={"detail":str(exc)})
    @api.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(request:Request,exc:sqlite3.IntegrityError):
        return JSONResponse(status_code=409,content={"detail":"Conflicto de integridad; no se aplicaron cambios."})
    @api.exception_handler(sqlite3.OperationalError)
    async def database_busy(request:Request,exc:sqlite3.OperationalError):
        if "locked" in str(exc).lower() or "busy" in str(exc).lower():
            return JSONResponse(status_code=503,content={"detail":"Base ocupada. Vuelva a intentar."})
        return JSONResponse(status_code=500,content={"detail":"Error de acceso a la base."})

    @api.get("/")
    def index(): return FileResponse(ROOT/"web"/"index.html")

    @api.get("/api/config")
    def settings():
        with connection(path) as con:
            return {"reloj":s.now(con),"importado":bool(config(con,"paquete_sha256")),
                "operadores":s.OPERADORES,"centros":s.all_rows(con,"SELECT id,nombre FROM centro ORDER BY id"),
                "profesionales":[r[0] for r in con.execute("SELECT DISTINCT profesional_id FROM franja ORDER BY profesional_id")],
                "boxes":[r[0] for r in con.execute("SELECT DISTINCT box FROM franja ORDER BY box")]}

    @api.post("/api/reloj")
    def clock(data:Clock):
        with connection(path,write=True) as con:
            return {"reloj":s.advance(con,data.valor)}

    @api.get("/api/agenda")
    def agenda(dia:date,centro:str|None=None,profesional:str|None=None,box:str|None=None):
        with connection(path) as con:
            return s.agenda(con,dia.isoformat(),centro,profesional,box)

    @api.post("/api/citas/{cita_id}/estado")
    def change(cita_id:str,data:StateChange):
        with connection(path,write=True) as con:
            return s.change_state(con,cita_id,data.estado,data.operador,data.estado_esperado)

    @api.get("/api/citas/{cita_id}/eventos")
    def events(cita_id:str):
        with connection(path) as con:
            s.one(con,"SELECT id FROM cita WHERE id=?",(cita_id,),"Cita")
            return s.all_rows(con,"SELECT * FROM evento_cita WHERE cita_id=? ORDER BY id",(cita_id,))

    @api.get("/api/cupos")
    def cupos(centro:str|None=None,dia:date|None=None):
        with connection(path) as con:
            return s.releases(con,centro,dia.isoformat() if dia else None)

    @api.get("/api/cupos/{evento_id}")
    def cupo(evento_id:int):
        with connection(path) as con: return s.detail(con,evento_id)

    @api.post("/api/cupos/{evento_id}/ofertas", status_code=201)
    def offer(evento_id:int,data:Operator):
        with connection(path,write=True) as con: return s.create_offer(con,evento_id,data.operador)

    @api.post("/api/ofertas/{oferta_id}/respuesta")
    def response(oferta_id:int,data:Response):
        with connection(path,write=True) as con: return s.respond(con,oferta_id,data.respuesta,data.operador)

    @api.get("/api/indicadores")
    def indicators(centro:str|None=None,dia:date|None=None):
        with connection(path) as con: return s.metrics(con,centro,dia.isoformat() if dia else None)

    @api.get("/api/recordatorios")
    def reminders(centro:str|None=None):
        with connection(path) as con:
            sql=s.CITA_SQL+" WHERE f.inicio>? AND c.estado IN ('agendada','confirmada')"
            args=[s.now(con)]
            if centro: sql+=" AND f.centro_id=?";args.append(centro)
            rows=s.all_rows(con,sql,args)
            for r in rows:
                r["inasistencias_90_dias"]=s.risk_count(con,r["paciente_id"],s.now(con)[:10])
                r["riesgo"]=r["inasistencias_90_dias"]>=2
            return sorted(rows,key=lambda r:(not r["riesgo"],r["inicio"],r["id"]))

    api.mount("/web",StaticFiles(directory=ROOT/"web"),name="web")
    api.mount("/panel",StaticFiles(directory=ROOT/"panel",html=True),name="panel")
    return api

app=create_app()
