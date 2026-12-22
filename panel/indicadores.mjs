// Contrato: una fila resumida por franja liberada (no por oferta).
// El adaptador de agenda debe producir estas filas según R2 y el período/centro elegido.
export const motivos = Object.freeze({
  sin_elegibles: "Sin pacientes elegibles",
  sin_aceptacion: "Ofertas sin aceptación",
  expirada: "Cupo expirado",
  reemplazo_cancelado: "Reemplazo cancelado",
  reemplazo_no_asistio: "Reemplazo no asistió",
  sin_determinar: "Sin determinar",
});

const estados = new Set(["pendiente", "reasignada", "recuperada", "perdida"]);

export function calcularIndicadores(franjas) {
  if (!Array.isArray(franjas)) throw new TypeError("Se requiere un arreglo de franjas.");
  const ids = new Set();
  const resultado = {
    liberadas: 0, reasignadas: 0, recuperadas: 0, perdidas: 0,
    pendientes: 0, finalizadas: 0, minutosRecuperados: 0,
    tasaRecuperacion: null, motivos: Object.create(null),
  };
  for (const f of franjas) {
    if (!f || typeof f.id !== "string" || !f.id.trim() || ids.has(f.id)) {
      throw new TypeError("Cada franja debe tener un identificador único.");
    }
    if (!Number.isSafeInteger(f.duracionMin) || f.duracionMin <= 0 ||
        !estados.has(f.estado) || typeof f.reasignadaAlgunaVez !== "boolean") {
      throw new TypeError("Franja inválida: " + f.id);
    }
    if (["reasignada", "recuperada"].includes(f.estado) && !f.reasignadaAlgunaVez) {
      throw new TypeError("La reserva de reemplazo es obligatoria: " + f.id);
    }
    if (f.estado === "perdida" ? !Object.hasOwn(motivos, f.motivo) : f.motivo != null) {
      throw new TypeError("Motivo de pérdida inválido: " + f.id);
    }
    if (["reemplazo_cancelado", "reemplazo_no_asistio"].includes(f.motivo) &&
        !f.reasignadaAlgunaVez) {
      throw new TypeError("Falta la reserva de reemplazo: " + f.id);
    }
    ids.add(f.id);
    resultado.liberadas++;
    if (f.reasignadaAlgunaVez) resultado.reasignadas++;
    if (f.estado === "recuperada") {
      resultado.recuperadas++;
      resultado.minutosRecuperados += f.duracionMin;
      if (!Number.isSafeInteger(resultado.minutosRecuperados)) {
        throw new RangeError("Total de minutos fuera del rango seguro.");
      }
    } else if (f.estado === "perdida") {
      resultado.perdidas++;
      resultado.motivos[f.motivo] = (resultado.motivos[f.motivo] ?? 0) + 1;
    } else {
      resultado.pendientes++;
    }
  }
  resultado.finalizadas = resultado.recuperadas + resultado.perdidas;
  if (resultado.finalizadas) {
    resultado.tasaRecuperacion = resultado.recuperadas / resultado.finalizadas;
  }
  return resultado;
}

// El precio es un supuesto en pesos chilenos enteros, sin IVA ni margen inferidos.
// null significa que no se proporcionó precio. El cero es un valor válido.
export function estimarIngresoBruto(recuperadas, valorConsultaCLP) {
  if (!Number.isSafeInteger(recuperadas) || recuperadas < 0) {
    throw new TypeError("Cantidad de atenciones inválida.");
  }
  if (valorConsultaCLP === null) return null;
  if (!Number.isSafeInteger(valorConsultaCLP) || valorConsultaCLP < 0) {
    throw new TypeError("Ingrese un valor entero no negativo en CLP.");
  }
  const total = recuperadas * valorConsultaCLP;
  if (!Number.isSafeInteger(total)) throw new RangeError("Estimación fuera del rango seguro.");
  return total;
}
