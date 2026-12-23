import test from "node:test";
import assert from "node:assert/strict";
import {formatCL,parseCL,formatDatesInText} from "./fechas.mjs";
test("fecha y hora de Chile sin conversión de zona",()=>{
 assert.equal(formatCL("2026-12-16 12:00:00"),"16/12/2026 12:00:00");
 assert.equal(parseCL("16/12/2026"),"2026-12-16");
 assert.equal(parseCL("17/12/2026 09:00",true),"2026-12-17T09:00:00");
 assert.equal(parseCL("17/12/2026 09:00:01",true),"2026-12-17T09:00:01");
 assert.equal(formatDatesInText("ingreso 2026-11-28."),"ingreso 28/11/2026.");
});
test("rechaza fechas ambiguas e inválidas y horas fuera de rango",()=>{
 for (const v of ["12/16/2026","31/02/2026","29/02/2026","01/00/2026","1/12/2026"])assert.throws(()=>parseCL(v));
 for(const v of ["17/12/2026 24:00","17/12/2026 12:60","17/12/2026 12:00:60"])assert.throws(()=>parseCL(v,true));
 assert.equal(parseCL("29/02/2028"),"2028-02-29");
});
