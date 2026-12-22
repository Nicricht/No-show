import { test } from "node:test";
import assert from "node:assert/strict";
import { calcularIndicadores, estimarIngresoBruto } from "./indicadores.mjs";

function franja(id, estado, reasignadaAlgunaVez, extras = {}) {
  return { id, estado, reasignadaAlgunaVez, duracionMin: 30, ...extras };
}
test("separar reemplazos reservados, atendidos, perdidos y pendientes", () => {
  const m = calcularIndicadores([
    franja("a","recuperada",true), franja("b","recuperada",true,{duracionMin:45}),
    franja("c","reasignada",true), franja("d","perdida",true,{motivo:"reemplazo_no_asistio"}),
    franja("e","perdida",false,{motivo:"sin_elegibles"}), franja("f","pendiente",false),
  ]);
  assert.equal(m.liberadas, 6);
  assert.equal(m.reasignadas, 4);
  assert.equal(m.recuperadas, 2);
  assert.equal(m.perdidas, 2);
  assert.equal(m.pendientes, 2);
  assert.equal(m.finalizadas, 4);
  assert.equal(m.tasaRecuperacion, .5);
  assert.equal(m.minutosRecuperados, 75);
  assert.equal(m.motivos.reemplazo_no_asistio, 1);
  assert.equal(m.motivos.sin_elegibles, 1);
});
test("evitar doble conteo de la misma franja", () => {
  assert.throws(() => calcularIndicadores([franja("a","recuperada",true),franja("a","recuperada",true)]));
});
test("duraciones iguales se suman por ID, no por valor distinto", () => {
  assert.equal(calcularIndicadores([franja("a","recuperada",true),franja("b","recuperada",true)]).minutosRecuperados,60);
});
test("sin finalizadas la tasa no aplica", () => {
  assert.equal(calcularIndicadores([]).tasaRecuperacion,null);
  assert.equal(calcularIndicadores([franja("a","reasignada",true)]).tasaRecuperacion,null);
});
test("sin recuperaciones y con pérdida, la tasa es cero", () => {
  assert.equal(calcularIndicadores([franja("a","perdida",false,{motivo:"expirada"})]).tasaRecuperacion,0);
});
test("rechazar estados y duraciones inválidos", () => {
  assert.throws(() => calcularIndicadores([franja("a","recuperada",false)]));
  assert.throws(() => calcularIndicadores([franja("a","desconocida",true)]));
  assert.throws(() => calcularIndicadores([franja("a","pendiente",false,{duracionMin:0})]));
  assert.throws(() => calcularIndicadores([franja("a","perdida",false,{motivo:"reemplazo_no_asistio"})]));
  assert.throws(() => calcularIndicadores([franja("a","recuperada",true,{motivo:"expirada"})]));
});
test("ingreso solo con monto supuesto válido", () => {
  assert.equal(estimarIngresoBruto(40,35000),1400000);
  assert.equal(estimarIngresoBruto(4,null),null);
  assert.equal(estimarIngresoBruto(4,0),0);
  assert.equal(estimarIngresoBruto(0,35000),0);
  for (const invalido of [-1,1.5,NaN,Infinity,"35000"]) {
    assert.throws(() => estimarIngresoBruto(4,invalido));
  }
  assert.throws(() => estimarIngresoBruto(2,Number.MAX_SAFE_INTEGER));
  assert.throws(() => estimarIngresoBruto(-1,35000));
});
