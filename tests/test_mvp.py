import os
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import json
import zipfile

from fastapi.testclient import TestClient
from app.db import init, connection
from app.import_data import import_package
from app.main import create_app
from app import service

if os.environ.get('NOSHOW_SOCKETLESS_TEST') == '1':
    from socketless import MemoryLoop
    from functools import partial
    TestClient=partial(TestClient, backend_options={'loop_factory':MemoryLoop})

OP="SEC-01"
class FixtureTests(unittest.TestCase):
    """Datos artificiales de prueba, independientes del paquete UC CHRISTUS."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"test.sqlite"
        init(self.db)
        with connection(self.db,write=True) as con:
            con.executemany("INSERT INTO centro VALUES (?,?,?,?,?)",[("A","Centro prueba A","X1","13","13123"),("B","Centro prueba B","X2","13","13123")])
            con.execute("INSERT INTO especialidad VALUES ('3','Cardiología')")
            con.execute("INSERT INTO especialidad VALUES ('12','Dermatología')")
            con.executemany("INSERT INTO paciente VALUES (?,'7')",[(x,) for x in ["p0","p1","p2","p3","p4","p5","busy"]])
            con.executemany("INSERT INTO franja VALUES (?,?,?,?,?,?,?)",[(1,"A","doc1","b1","2026-12-17 10:00:00",30,"3"),(2,"A","doc2","b2","2026-12-17 10:00:00",30,"12"),(3,"A","doc1","b1","2026-12-17 10:30:00",30,"3")])
            con.execute("INSERT INTO cita VALUES ('c1',1,'p0','1','confirmada',NULL)")
            con.execute("INSERT INTO cita VALUES ('c2',2,'busy','1','confirmada',NULL)")
            con.execute("INSERT INTO cita VALUES ('c3',3,'p0','1','agendada',NULL)")
            con.executemany("INSERT INTO solicitud_espera VALUES (?,?,?,?,?,?)",[
              (1,"p1","A","3",1,"2026-12-01"),(2,"p2","A","3",1,"2026-11-28"),(3,"p3","A","3",2,"2026-11-20"),
              (4,"p4","B","3",1,"2026-10-01"),(5,"p5","A","12",1,"2026-10-01"),(6,"busy","A","3",1,"2026-10-01")])
            con.executemany("INSERT INTO asistencia_historica VALUES (?,?,?,?)",[(1,"p0","2026-09-17","no_asistio"),(2,"p0","2026-11-20","no_asistio"),(3,"p0","2026-09-16","no_asistio")])
        self.client=TestClient(create_app(self.db))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)

    def post(self,path,data,code=200):
        r=self.client.post(path,json=data)
        self.assertEqual(r.status_code,code,r.text)
        return r.json()

    def change(self,cid,target,expected,code=200):
        return self.post(f"/api/citas/{cid}/estado",{"estado":target,"estado_esperado":expected,"operador":OP},code)

    def cancel(self):
        return self.change("c1","cancelada","confirmada")["evento_id"]

    def test_filter_ranking_and_conflict(self):
        event=self.cancel()
        d=self.client.get(f"/api/cupos/{event}").json()
        self.assertEqual([r["paciente_id"] for r in d["candidatos"]],["p2","p1","p3"])
        self.assertEqual(d["estado_cupo"],"disponible")

    def test_rejection_no_answer_accept_and_metrics(self):
        event=self.cancel()
        first=self.post(f"/api/cupos/{event}/ofertas",{"operador":OP},201)
        self.assertEqual(first["paciente_id"],"p2")
        second=self.post(f"/api/ofertas/{first['id']}/respuesta",{"operador":OP,"respuesta":"rechaza"})["cupo"]["ofertas"][1]
        self.assertEqual(second["paciente_id"],"p1")
        third=self.post(f"/api/ofertas/{second['id']}/respuesta",{"operador":OP,"respuesta":"no_contesta"})["cupo"]["ofertas"][2]
        self.assertEqual(third["paciente_id"],"p3")
        result=self.post(f"/api/ofertas/{third['id']}/respuesta",{"operador":OP,"respuesta":"acepta"})
        rid=result["cita_reemplazo"]
        again=self.post(f"/api/ofertas/{third['id']}/respuesta",{"operador":OP,"respuesta":"acepta"})
        self.assertEqual(again["cita_reemplazo"],rid)
        self.assertEqual(len(result["cupo"]["ofertas"]),3)
        self.assertEqual(self.client.get("/api/indicadores").json()["franjas"][0]["estado"],"reasignada")
        self.change(rid,"confirmada","agendada")
        self.post("/api/reloj",{"valor":"2026-12-17T10:00"})
        self.change(rid,"llego","confirmada")
        self.change(rid,"atendida","llego")
        d=self.client.get("/api/indicadores").json()
        self.assertEqual(d["franjas"],[{"id":"1","duracionMin":30,"estado":"recuperada","reasignadaAlgunaVez":True}])
        self.assertEqual(d["ofertas"],3)
        with connection(self.db,write=True) as con:
            with self.assertRaises(sqlite3.IntegrityError):con.execute("DELETE FROM oferta WHERE id=?",(first["id"],))
            with self.assertRaises(sqlite3.IntegrityError):con.execute("UPDATE oferta SET respuesta='acepta' WHERE id=?",(first["id"],))

    def test_exact_60_minutes(self):
        self.post("/api/reloj",{"valor":"2026-12-17T09:00"})
        self.assertTrue(self.change("c1","cancelada","confirmada")["cupo_liberado"])

    def test_59min59sec(self):
        self.post("/api/reloj",{"valor":"2026-12-17T09:00:01"})
        self.assertFalse(self.change("c1","cancelada","confirmada")["cupo_liberado"])
        self.assertEqual(self.client.get("/api/cupos").json(),[])

    def test_invalid_transitions_and_early_no_show(self):
        self.change("c1","atendida","confirmada",409)
        self.change("c1","no_asistio","confirmada",409)
        self.post("/api/reloj",{"valor":"2026-12-17T10:00"})
        self.assertFalse(self.change("c1","no_asistio","confirmada")["cupo_liberado"])
        self.change("c1","llego","no_asistio",409)

    def test_no_early_attendance_but_early_check_in_allowed(self):
        self.change("c1","llego","confirmada")
        self.change("c1","atendida","llego",409)
        events=self.client.get("/api/citas/c1/eventos").json()
        self.assertEqual(len(events),1)
        self.post("/api/reloj",{"valor":"2026-12-17T10:00"})
        self.change("c1","atendida","llego")

    def test_offer_expires_without_fabricating_response(self):
        eid=self.cancel()
        offer=self.post(f'/api/cupos/{eid}/ofertas',{'operador':OP},201)
        self.post('/api/reloj',{'valor':'2026-12-17T10:00'})
        d=self.client.get(f'/api/cupos/{eid}').json()
        self.assertEqual(d['estado_cupo'],'vencido')
        self.assertIsNone(d['ofertas'][0]['respuesta'])
        self.post(f'/api/ofertas/{offer["id"]}/respuesta',{'operador':OP,'respuesta':'acepta'},409)
        m=self.client.get('/api/indicadores').json()
        self.assertEqual(m['franjas'][0]['motivo'],'expirada')
        self.assertEqual(m['franjas'][0]['estado'],'perdida')

    def test_full_transition_matrix(self):
        allowed={('agendada','confirmada'),('agendada','cancelada'),('agendada','no_asistio'),('confirmada','llego'),('confirmada','cancelada'),('confirmada','no_asistio'),('llego','atendida')}
        states=list(service.STATES)
        with connection(self.db,write=True) as con:
            for source in states:
                for target in states:
                    con.execute('SAVEPOINT pair')
                    try:
                        con.execute('INSERT INTO paciente VALUES (?,?)',('matrix','7'))
                        con.execute("INSERT INTO franja VALUES(99,'B','matrix-doc','matrix-box','2026-12-18 10:00:00',30,'3')")
                        con.execute('INSERT INTO cita VALUES (?,?,?,?,?,NULL)',('matrix',99,'matrix','1',source))
                        if (source,target) in allowed:
                            con.execute('UPDATE cita SET estado=? WHERE id=?',(target,'matrix'))
                        else:
                            with self.assertRaises(sqlite3.IntegrityError):con.execute('UPDATE cita SET estado=? WHERE id=?',(target,'matrix'))
                    finally:
                        con.execute('ROLLBACK TO pair')
                        con.execute('RELEASE pair')

    def test_risk_boundary(self):
        with connection(self.db) as con:
            self.assertEqual(service.risk_count(con,"p0","2026-12-16"),2)

    def test_r6_overlap_and_contiguous(self):
        with connection(self.db,write=True) as con:
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("INSERT INTO franja VALUES (4,'A','doc3','b1','2026-12-17 10:15:00',30,'3')")
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("INSERT INTO franja VALUES (4,'A','doc1','b3','2026-12-17 10:15:00',30,'3')")
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute("INSERT INTO cita VALUES ('new',2,'p1','1','agendada',NULL)")
            self.assertEqual(con.execute("SELECT count(*) FROM franja").fetchone()[0],3)

    def test_concurrent_create_and_accept(self):
        eid=self.cancel()
        def create():
            try:
                with connection(self.db,write=True) as con:return service.create_offer(con,eid,OP)["id"]
            except service.DomainError:return None
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(lambda _:create(),range(2)))
        self.assertEqual(sum(r is not None for r in results),1)
        oid=next(r for r in results if r is not None)
        def accept():
            with connection(self.db,write=True) as con:return service.respond(con,oid,"acepta",OP)["cita_reemplazo"]
        with ThreadPoolExecutor(max_workers=2) as pool: reservations=list(pool.map(lambda _:accept(),range(2)))
        self.assertEqual(reservations[0],reservations[1])
        with connection(self.db) as con:self.assertEqual(con.execute("SELECT count(*) FROM cita WHERE oferta_origen_id=?",(oid,)).fetchone()[0],1)

    def test_revalidate_when_patient_gets_another_reservation(self):
        event=self.cancel()
        first=self.post(f"/api/cupos/{event}/ofertas",{"operador":OP},201)
        with connection(self.db,write=True) as con:
            con.execute("INSERT INTO franja VALUES(4,'B','doc3','b1','2026-12-17 10:00:00',30,'3')")
            con.execute("INSERT INTO cita VALUES('new',4,'p2','1','confirmada',NULL)")
        self.post(f"/api/ofertas/{first['id']}/respuesta",{"operador":OP,"respuesta":"acepta"},409)
        self.assertIsNone(self.client.get(f"/api/cupos/{event}").json()["ofertas"][0]["respuesta"])

    def test_clock_and_empty_panel(self):
        self.post("/api/reloj",{"valor":"2026-12-15T12:00"},409)
        self.assertEqual(self.client.get("/api/indicadores").json()["franjas"],[])
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/panel/indicadores.mjs").status_code,200)
        spec=create_app(self.db).openapi()
        params=spec['paths']['/api/ofertas/{oferta_id}/respuesta']['post']['parameters']
        self.assertEqual([(p['name'],p['in']) for p in params],[('oferta_id','path')])

    def test_repeated_release_same_slot_counted_once(self):
        eid=self.cancel()
        o=self.post(f'/api/cupos/{eid}/ofertas',{'operador':OP},201)
        rid=self.post(f'/api/ofertas/{o["id"]}/respuesta',{'operador':OP,'respuesta':'acepta'})['cita_reemplazo']
        second=self.change(rid,'cancelada','agendada')['evento_id']
        nxt=self.post(f'/api/cupos/{second}/ofertas',{'operador':OP},201)
        self.assertNotEqual(nxt['paciente_id'],o['paciente_id'])
        rid2=self.post(f'/api/ofertas/{nxt["id"]}/respuesta',{'operador':OP,'respuesta':'acepta'})['cita_reemplazo']
        self.change(rid2,'confirmada','agendada')
        self.post('/api/reloj',{'valor':'2026-12-17T10:00'})
        self.change(rid2,'llego','confirmada')
        self.change(rid2,'atendida','llego')
        m=self.client.get('/api/indicadores').json()
        self.assertEqual(m['eventos_liberacion'],2)
        self.assertEqual(len(m['franjas']),1)
        self.assertEqual(m['franjas'][0]['estado'],'recuperada')
        self.assertEqual(m['franjas'][0]['duracionMin'],30)

@unittest.skipUnless(os.environ.get("NOSHOW_PACKAGE"),"Indique NOSHOW_PACKAGE con el ZIP oficial para ejecutar CA1–CA5.")
class OfficialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"official.sqlite"
        source=Path(os.environ["NOSHOW_PACKAGE"])
        self.counts=import_package(source,self.db)
        if source.is_file():
            with zipfile.ZipFile(source) as z:
                name=next(n for n in z.namelist() if n.endswith("/ejemplos_aceptacion.json"))
                self.examples=json.loads(z.read(name).decode("utf-8-sig"))
        else:
            self.examples=json.loads(next(source.rglob("ejemplos_aceptacion.json")).read_text(encoding="utf-8-sig"))
        self.client=TestClient(create_app(self.db))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)

    def post(self,url,data,code=200):
        r=self.client.post(url,json=data)
        self.assertEqual(r.status_code,code,r.text)
        return r.json()

    def cancel(self,cid):
        return self.post(f"/api/citas/{cid}/estado",{"estado":"cancelada","estado_esperado":"confirmada","operador":OP})

    def test_browser_demo_isolation_and_non_destructive_reset(self):
        from app.demo import COOKIE
        app=create_app(self.db, isolated=True, session_dir=Path(self.tmp.name)/"sessions")
        with TestClient(app) as a, TestClient(app) as b:
            self.assertEqual(a.post("/api/demo/nueva").status_code,409)
            self.assertEqual(a.get("/api/config").status_code,200)
            self.assertEqual(b.get("/api/config").status_code,200)
            first=a.cookies.get(COOKIE)
            self.assertNotEqual(first,b.cookies.get(COOKIE))
            result=a.post("/api/citas/CIT-0068/estado",json={"estado":"cancelada","estado_esperado":"confirmada","operador":OP})
            self.assertEqual(result.status_code,200,result.text)
            eid=result.json()["evento_id"]
            self.assertEqual(a.post(f"/api/cupos/{eid}/ofertas",json={"operador":OP}).status_code,201)
            self.assertEqual(b.get("/api/cupos").json(),[])
            self.assertEqual(a.post("/api/reloj",json={"valor":"2026-12-17T09:00"}).status_code,200)
            self.assertEqual(b.get("/api/config").json()["reloj"],"2026-12-16 12:00:00")
            self.assertEqual(a.post("/api/demo/nueva").status_code,200)
            self.assertNotEqual(first,a.cookies.get(COOKIE))
            self.assertEqual(a.get("/api/config").json()["reloj"],"2026-12-16 12:00:00")
            self.assertEqual(a.get("/api/cupos").json(),[])
            previous=Path(self.tmp.name)/"sessions"/(first+".sqlite3")
            with connection(previous) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM oferta").fetchone()[0],1)
            with connection(self.db) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM oferta").fetchone()[0],0)

    def test_demo_rejects_unknown_session_for_mutation(self):
        from app.demo import COOKIE
        app=create_app(self.db, isolated=True, session_dir=Path(self.tmp.name)/"sessions")
        with TestClient(app) as client:
            client.cookies.set(COOKIE,"../../outside")
            self.assertEqual(client.post("/api/reloj",json={"valor":"2026-12-17T09:00"}).status_code,409)
            client.cookies.clear()
            self.assertEqual(client.get("/api/config").status_code,200)
            self.assertEqual(len(list((Path(self.tmp.name)/"sessions").glob("*.sqlite3"))),1)

    def test_ca1_and_real_cardiology(self):
        self.assertEqual(self.counts["citas"],153)
        self.assertEqual(self.counts["espera"],40)
        self.assertEqual(self.counts["historial"],396)
        result=self.cancel("CIT-0068")
        d=self.client.get(f"/api/cupos/{result['evento_id']}").json()
        self.assertEqual([c["paciente_id"] for c in d["candidatos"][:3]],self.examples["CA1"]["esperado_orden"])
        self.assertNotIn("PAC-070",[c["paciente_id"] for c in d["candidatos"]])

    def test_ca2(self):
        eid=self.cancel("CIT-0068")["evento_id"]
        first=self.post(f"/api/cupos/{eid}/ofertas",{"operador":OP},201)
        self.assertEqual(first["paciente_id"],self.examples["CA2"]["ofertas"][0]["paciente_id"])
        d=self.post(f"/api/ofertas/{first['id']}/respuesta",{"respuesta":"rechaza","operador":OP})["cupo"]
        self.assertEqual(len(d["ofertas"]),self.examples["CA2"]["esperado_ofertas_registradas"])
        self.assertEqual(d["ofertas"][1]["paciente_id"],self.examples["CA2"]["esperado_siguiente"])

    def test_ca3(self):
        self.post("/api/reloj",{"valor":self.examples["CA3"]["cancelada_en"]})
        self.assertEqual(self.cancel("CIT-0068")["cupo_liberado"],self.examples["CA3"]["esperado_cupo_liberado"])

    def test_ca4(self):
        agenda=self.client.get("/api/agenda?dia=2026-12-16").json()
        c=next(c for c in agenda if c["estado"]=="atendida")
        self.post(f"/api/citas/{c['id']}/estado",{"estado":"no_asistio","estado_esperado":"atendida","operador":OP},409)

    def test_ca5(self):
        case=self.examples["CA5"]
        rows=self.client.get("/api/agenda?dia="+case["fecha_referencia"]).json()
        self.assertTrue(any(c["paciente_id"]==case["paciente_id"] and c["riesgo"]==case["esperado_riesgo_inasistencia"] for c in rows))

    def test_dermatology_and_idempotent_import(self):
        eid=self.cancel("CIT-0088")["evento_id"]
        d=self.client.get(f"/api/cupos/{eid}").json()
        self.assertEqual(d["siguiente"]["paciente_id"],self.examples["ejemplos_adicionales_con_los_archivos"]["cupo_dermatologia"]["esperado_primero"])
        self.assertNotIn("PAC-060",[r["paciente_id"] for r in d["candidatos"]])
        again=import_package(Path(os.environ["NOSHOW_PACKAGE"]),self.db)
        self.assertEqual(again["estado"],"ya_importado")
        self.assertEqual(len(self.client.get("/api/cupos").json()),1)

    def test_imported_losses_are_distinguished(self):
        metrics=self.client.get('/api/indicadores').json()
        self.assertEqual(metrics['cancelaciones_sin_hora'],5)
        self.assertEqual(metrics['inasistencias'],9)
        self.assertEqual(metrics['franjas'],[])

if __name__=="__main__": unittest.main()
