import { calcularIndicadores, estimarIngresoBruto, motivos } from "./indicadores.mjs";

// Escenario ilustrativo creado para probar el panel. No proviene del dataset oficial.
const franjas = [
  { id: "D-01", duracionMin: 30, estado: "recuperada", reasignadaAlgunaVez: true },
  { id: "D-02", duracionMin: 30, estado: "recuperada", reasignadaAlgunaVez: true },
  { id: "D-03", duracionMin: 45, estado: "recuperada", reasignadaAlgunaVez: true },
  { id: "D-04", duracionMin: 30, estado: "recuperada", reasignadaAlgunaVez: true },
  { id: "D-05", duracionMin: 30, estado: "perdida", reasignadaAlgunaVez: false, motivo: "sin_elegibles" },
  { id: "D-06", duracionMin: 30, estado: "perdida", reasignadaAlgunaVez: true, motivo: "reemplazo_no_asistio" },
  { id: "D-07", duracionMin: 30, estado: "reasignada", reasignadaAlgunaVez: true },
  { id: "D-08", duracionMin: 30, estado: "pendiente", reasignadaAlgunaVez: false },
];
const m = calcularIndicadores(franjas);
const entero = new Intl.NumberFormat("es-CL");
const pesos = new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP" });
const porcentaje = new Intl.NumberFormat("es-CL", { style: "percent", maximumFractionDigits: 1 });
const poner = (id, texto) => { document.getElementById(id).textContent = texto; };
for (const campo of ["liberadas", "reasignadas", "recuperadas", "perdidas", "pendientes", "finalizadas"]) {
  poner(campo, entero.format(m[campo]));
}
poner("tasa", m.tasaRecuperacion === null ? "No aplica" : porcentaje.format(m.tasaRecuperacion));
poner("tiempo", `${Math.floor(m.minutosRecuperados / 60)} h ${m.minutosRecuperados % 60} min`);
const barras = document.getElementById("distribucion");
for (const [estado, cantidad] of [["recuperadas", m.recuperadas], ["perdidas", m.perdidas], ["pendientes", m.pendientes]]) {
  const segmento = document.createElement("span");
  segmento.className = estado;
  segmento.style.flex = String(cantidad);
  segmento.hidden = !cantidad;
  barras.append(segmento);
}
barras.setAttribute("aria-label", `${m.recuperadas} recuperadas, ${m.perdidas} perdidas, ${m.pendientes} pendientes`);
const lista = document.getElementById("motivos");
for (const [codigo, cantidad] of Object.entries(m.motivos)) {
  const li = document.createElement("li");
  li.textContent = `${motivos[codigo]}: ${cantidad}`;
  lista.append(li);
}
if (!lista.children.length) lista.textContent = "Sin pérdidas finalizadas.";
const precio = document.getElementById("precio");
function actualizar() {
  try {
    const texto = precio.value.trim();
    if (precio.validity.badInput || (texto && !/^\d+$/.test(texto))) throw new TypeError("Ingrese pesos enteros no negativos.");
    const total = estimarIngresoBruto(m.recuperadas, texto === "" ? null : Number(texto));
    poner("ingreso", total === null ? "Sin estimación" : pesos.format(total));
    poner("error", "");
    precio.removeAttribute("aria-invalid");
  } catch (error) {
    poner("ingreso", "Sin estimación");
    poner("error", error.message);
    precio.setAttribute("aria-invalid", "true");
  }
}
precio.addEventListener("input", actualizar);
actualizar();
