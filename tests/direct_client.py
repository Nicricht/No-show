"""Alternativa local sin sockets. Ejecuta endpoints FastAPI directamente.

No sustituye la suite HTTP de TestClient que corre por defecto y en CI.
"""
import inspect
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from pydantic import BaseModel, ValidationError
from app.service import DomainError
from app.db import ROOT
import sqlite3

class Response:
    def __init__(self,status_code,data):
        self.status_code=status_code
        self.data=data
        self.text=str(data)
    def json(self): return self.data

class DirectClient:
    def __init__(self,app): self.app=app
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def get(self,path): return self.request("GET",path)
    def post(self,path,json): return self.request("POST",path,json)
    def request(self,method,url,body=None):
        parsed=urlsplit(url)
        if parsed.path.startswith(("/web/","/panel/")) and method=="GET":
            p=ROOT/parsed.path.lstrip("/")
            return Response(200 if p.is_file() else 404,None)
        for route in self.app.routes:
            if not hasattr(route,"methods") or method not in route.methods: continue
            match=route.path_regex.fullmatch(parsed.path)
            if not match: continue
            args=match.groupdict()
            query=parse_qs(parsed.query)
            for key,value in query.items(): args[key]=value[0]
            try:
                for name,param in inspect.signature(route.endpoint).parameters.items():
                    typ=param.annotation
                    if isinstance(typ,type) and issubclass(typ,BaseModel):
                        args[name]=typ.model_validate(body)
                    elif name in args and typ is int: args[name]=int(args[name])
                    elif name in args and (typ is date or date in getattr(typ,"__args__",())): args[name]=date.fromisoformat(args[name])
                result=route.endpoint(**args)
                return Response(getattr(result,"status_code",None) or route.status_code or 200,result)
            except DomainError as exc:return Response(exc.status,{"detail":str(exc)})
            except (ValidationError, ValueError) as exc:return Response(422,{"detail":str(exc)})
            except sqlite3.IntegrityError:return Response(409,{"detail":"Conflicto de integridad"})
        return Response(404,{"detail":"No encontrado"})
