"""Reglas de negocio. Las mutaciones se llaman dentro de BEGIN IMMEDIATE."""
from datetime import datetime, date, timedelta
from uuid import uuid4
from .db import config, set_config, instant

STATES = {
    "agendada": {"confirmada","cancelada","no_asistio"},
    "confirmada": {"llego","cancelada","no_asistio"},
    "llego": {"atendida"},
    "atendida": set(), "cancelada": set(), "no_asistio": set()
}
OPERADORES = {"SEC-01":"Secretaria 1","SEC-02":"Secretaria 2"}
PRIORITIES = {1:"Alta",2:"Media",3:"Baja"}

class DomainError(Exception):
    def __init__(self,message,status=409):
        super().__init__(message)
        self.status=status

def all_rows(con, sql, params=()):
    return [dict(r) for r in con.execute(sql,params)]

def one(con, sql, params=(), label="Registro"):
    row=con.execute(sql,params).fetchone()
    if row is None: raise DomainError(label+" no encontrado.",404)
    return dict(row)

def now(con): return config(con,"reloj")
def operator(value):
    if value not in OPERADORES: raise DomainError("Seleccione una secretaria válida.",422)
    return value

def advance(con,value):
    value=instant(value)
    if value < now(con): raise DomainError("El reloj de demostración no puede retroceder.")
    set_config(con,"reloj",value)
    return value

def minutes_between(start,end):
    return (datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()/60

def recoverable(event):
    return event["estado_nuevo"]=="cancelada" and minutes_between(event["ocurrido_en"],event["inicio"])>=60

CITA_SQL = """SELECT c.*, f.centro_id,f.profesional_id,f.box,f.inicio,f.duracion_min,
 f.especialidad_codigo,e.nombre AS especialidad FROM cita c JOIN franja f ON c.franja_id=f.id
 JOIN especialidad e ON e.codigo=f.especialidad_codigo"""
EVENT_SQL = """SELECT ev.*, c.franja_id,c.paciente_id,f.inicio,f.duracion_min,f.centro_id,
 f.especialidad_codigo,f.box,f.profesional_id,e.nombre AS especialidad
 FROM evento_cita ev JOIN cita c ON c.id=ev.cita_id JOIN franja f ON f.id=c.franja_id
 JOIN especialidad e ON e.codigo=f.especialidad_codigo"""
OFFER_SQL = """SELECT o.*, s.paciente_id,s.prioridad,s.fecha_ingreso
 FROM oferta o JOIN solicitud_espera s ON s.id=o.solicitud_id"""

def change_state(con,cita_id,target,actor,expected):
    actor=operator(actor)
    c=one(con,CITA_SQL+" WHERE c.id=?",(cita_id,),"Cita")
    if c["estado"] != expected: raise DomainError("El estado cambió; actualice la agenda.")
    if target not in STATES[c["estado"]]: raise DomainError("Transición de estado no permitida.")
    clock=now(con)
    if target=="no_asistio" and clock<c["inicio"]:
        raise DomainError("La cita todavía no comienza.")
    if target=="atendida" and clock<c["inicio"]:
        raise DomainError("No se puede registrar una atención antes de la hora de inicio.")
    con.execute("UPDATE cita SET estado=? WHERE id=?",(target,cita_id))
    eid=con.execute("INSERT INTO evento_cita(cita_id,estado_anterior,estado_nuevo,ocurrido_en,operador) VALUES (?,?,?,?,?)",
        (cita_id,c["estado"],target,clock,actor)).lastrowid
    event=one(con,EVENT_SQL+" WHERE ev.id=?",(eid,))
    return {"cita_id":cita_id,"estado":target,"evento_id":eid,"cupo_liberado":recoverable(event)}

def event_info(con,event_id):
    e=one(con,EVENT_SQL+" WHERE ev.id=?",(event_id,),"Liberación")
    if not recoverable(e): raise DomainError("Este evento no libera un cupo según R2.")
    return e

def candidates(con,e,skip_offered=True):
    # Misma sede y especialidad; solicitud vigente; no otra cita superpuesta.
    sql="""SELECT s.* FROM solicitud_espera s WHERE s.centro_id=? AND s.especialidad_codigo=?
      AND s.fecha_ingreso<=?
      AND NOT EXISTS (SELECT 1 FROM oferta o WHERE o.solicitud_id=s.id AND o.respuesta='acepta')
      AND NOT EXISTS (SELECT 1 FROM cita c JOIN franja f ON f.id=c.franja_id
          WHERE c.paciente_id=s.paciente_id AND c.estado<>'cancelada'
          AND f.inicio<datetime(?,'+'||?||' minutes')
          AND ?<datetime(f.inicio,'+'||f.duracion_min||' minutes'))"""
    params=[e["centro_id"],e["especialidad_codigo"],now(con)[:10],e["inicio"],e["duracion_min"],e["inicio"]]
    if skip_offered:
        sql+=" AND NOT EXISTS (SELECT 1 FROM oferta o JOIN solicitud_espera prev ON prev.id=o.solicitud_id WHERE o.evento_id=? AND prev.paciente_id=s.paciente_id)"
        params.append(e["id"])
    sql+=" ORDER BY s.prioridad,s.fecha_ingreso,s.id"
    result=all_rows(con,sql,params)
    for r in result:
        r["prioridad_texto"]=PRIORITIES[r["prioridad"]]
        r["motivo"]=f"Misma especialidad y centro, sin conflicto. Prioridad {r['prioridad_texto']}, ingreso {r['fecha_ingreso']}."
    return result

def offers(con,event_id):
    return all_rows(con,OFFER_SQL+" WHERE o.evento_id=? ORDER BY o.id",(event_id,))

def event_status(con,e):
    history=offers(con,e["id"])
    if any(o["respuesta"]=="acepta" for o in history): return "reservado"
    if now(con)>=e["inicio"]: return "vencido"
    if any(o["respuesta"] is None for o in history): return "en_oferta"
    if not candidates(con,e): return "agotado"
    return "disponible"

def detail(con,event_id):
    e=event_info(con,event_id)
    status=event_status(con,e)
    history=offers(con,event_id)
    ranked=candidates(con,e) if status=="disponible" else []
    return {**e,"estado_cupo":status,"ofertas":history,"candidatos":ranked,"siguiente":ranked[0] if ranked else None}

def create_offer(con,event_id,actor):
    actor=operator(actor)
    e=event_info(con,event_id)
    status=event_status(con,e)
    if status!="disponible": raise DomainError("No hay una oferta disponible para crear: "+status)
    s=candidates(con,e)[0]
    oid=con.execute("INSERT INTO oferta(evento_id,solicitud_id,ofrecida_en,ofrecida_por) VALUES (?,?,?,?)",(event_id,s["id"],now(con),actor)).lastrowid
    return one(con,OFFER_SQL+" WHERE o.id=?",(oid,))

def respond(con,offer_id,response,actor):
    actor=operator(actor)
    if response not in {"acepta","rechaza","no_contesta"}: raise DomainError("Respuesta inválida.",422)
    o=one(con,OFFER_SQL+" WHERE o.id=?",(offer_id,),"Oferta")
    if o["respuesta"] is not None:
        if o["respuesta"]!=response: raise DomainError("La respuesta anterior es definitiva.")
        return {"oferta":o,"cita_reemplazo":next((x["id"] for x in all_rows(con,"SELECT id FROM cita WHERE oferta_origen_id=?",(offer_id,))),None),"cupo":detail(con,o["evento_id"])}
    e=event_info(con,o["evento_id"])
    clock=now(con)
    replacement=None
    if response=="acepta":
        if clock>=e["inicio"]: raise DomainError("El horario ya comenzó.")
        if not any(r["id"]==o["solicitud_id"] for r in candidates(con,e,False)):
            raise DomainError("El paciente ya no cumple elegibilidad. Registre otro resultado para continuar.")
        if con.execute("SELECT 1 FROM cita WHERE franja_id=? AND estado<>'cancelada'",(e["franja_id"],)).fetchone():
            raise DomainError("La franja ya tiene reserva.")
    con.execute("UPDATE oferta SET respuesta=?,respondida_en=?,registrada_por=? WHERE id=?",(response,clock,actor,offer_id))
    if response=="acepta":
        replacement="REC-"+uuid4().hex[:16]
        con.execute("INSERT INTO cita VALUES (?,?,?,NULL,'agendada',?)",(replacement,e["franja_id"],o["paciente_id"],offer_id))
    elif event_status(con,e)=="disponible":
        create_offer(con,e["id"],actor)
    return {"oferta":one(con,OFFER_SQL+" WHERE o.id=?",(offer_id,)),"cita_reemplazo":replacement,"cupo":detail(con,e["id"])}

def risk_count(con,pid,reference):
    end=date.fromisoformat(reference)
    start=(end-timedelta(days=90)).isoformat()
    # La agenda empieza el 16-12. El histórico termina el 15-12.
    return con.execute("""SELECT
      (SELECT count(*) FROM asistencia_historica WHERE paciente_id=? AND estado_final='no_asistio' AND fecha>=? AND fecha<?)
      + (SELECT count(*) FROM cita c JOIN franja f ON c.franja_id=f.id WHERE c.paciente_id=? AND c.estado='no_asistio' AND substr(f.inicio,1,10)>=? AND substr(f.inicio,1,10)<?)""",
      (pid,start,reference,pid,start,reference)).fetchone()[0]

def agenda(con,day,centro=None,profesional=None,box=None):
    date.fromisoformat(day)
    where=["substr(f.inicio,1,10)=?"]
    params=[day]
    for col,val in (("f.centro_id",centro),("f.profesional_id",profesional),("f.box",box)):
        if val:
            where.append(col+"=?");params.append(val)
    rows=all_rows(con,CITA_SQL+" WHERE "+" AND ".join(where)+" ORDER BY f.inicio,f.profesional_id,c.id",params)
    for r in rows:
        count=risk_count(con,r["paciente_id"],day)
        r.update(inasistencias_90_dias=count,riesgo=count>=2,transiciones=sorted(STATES[r["estado"]]))
    return rows

def releases(con,centro=None,day=None):
    rows=all_rows(con,EVENT_SQL+" WHERE ev.estado_nuevo='cancelada' ORDER BY ev.id DESC")
    return [dict(e,estado_cupo=event_status(con,e)) for e in rows if recoverable(e)
        and (not centro or e["centro_id"]==centro) and (not day or e["inicio"][:10]==day)]

def metrics(con,centro=None,day=None):
    events=releases(con,centro,day)
    groups={}
    for e in events: groups.setdefault(e["franja_id"],[]).append(e)
    rows=[]
    for fid,es in groups.items():
        es.sort(key=lambda e:e["id"])
        latest=es[-1]
        replacements=all_rows(con,"SELECT * FROM cita WHERE franja_id=? AND oferta_origen_id IS NOT NULL",(fid,))
        history=[o for e in es for o in offers(con,e["id"])]
        state="pendiente";reason=None
        if any(r["estado"]=="atendida" for r in replacements):
            state="recuperada"
        elif any(r["estado"]=="no_asistio" for r in replacements):
            state="perdida";reason="reemplazo_no_asistio"
        elif any(r["estado"] in {"agendada","confirmada","llego"} for r in replacements):
            state="reasignada"
        elif now(con)>=latest["inicio"]:
            state="perdida"
            if replacements: reason="reemplazo_cancelado"
            elif history and all(o["respuesta"] in {"rechaza","no_contesta"} for o in history): reason="sin_aceptacion"
            else: reason="expirada"
        rows.append({"id":str(fid),"duracionMin":latest["duracion_min"],"estado":state,"reasignadaAlgunaVez":bool(replacements),**({"motivo":reason} if reason else {})})
    cited=all_rows(con,CITA_SQL+" WHERE c.estado IN ('cancelada','no_asistio')")
    filtered=[c for c in cited if (not centro or c["centro_id"]==centro) and (not day or c["inicio"][:10]==day)]
    initial=0;late=0
    for c in filtered:
        if c["estado"]!="cancelada":continue
        event=con.execute(EVENT_SQL+" WHERE ev.cita_id=? AND ev.estado_nuevo='cancelada'",(c["id"],)).fetchone()
        if event is None: initial+=1
        elif not recoverable(event): late+=1
    return {"franjas":rows,"eventos_liberacion":len(events),"ofertas":sum(len(offers(con,e["id"])) for e in events),
        "cancelaciones_sin_hora":initial,"cancelaciones_tardias":late,
        "inasistencias":sum(c["estado"]=="no_asistio" for c in filtered)}
