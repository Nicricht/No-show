# Evaluación crítica de la propuesta No-Show
**Revisión interna desde la perspectiva de un jurado exigente. No representa al jurado real ni una pauta oficial.**

## Evidencia del paquete ficticio
Recuento directo de los CSV del ZIP entregado:
- Agenda: 153 citas, 4.590 minutos (76,5 horas) de duración total; 62 confirmadas, 39 atendidas, 38 agendadas, 9 no asistió, 5 canceladas. El período no está cerrado: no calcular una tasa final sobre todas las citas.
- Lista de espera: 40 registros. Historial: 396 registros, 308 asistió, 51 no asistió y 37 cancelada.
- Historial: 51/396 = 12,9% de registros no asistió; 37/396 = 9,3% cancelados; 88/396 = 22,2% de ambos estados. No equivale a horas perdidas, no indica cuáles cancelaciones se podían recuperar y no representa estadísticas reales de UC CHRISTUS.

## Evidencia funcional
- CA1: CIT-0068 (Cardiología, 17/12/2026 10:00), PAC-022 primero; CA2: rechazo -> PAC-014 y dos ofertas persistentes.
- CA3: cancelación 30 minutos antes no ofrece el cupo; límites exactos de 60 minutos y 59:59 probados.
- CA4: atendida -> no asistió rechazado; CA5: PAC-052 marcado por dos inasistencias en la ventana de 90 días.
- Prueba de recuperación: rechazo, no respuesta y aceptación de un tercer paciente; agendada -> confirmada -> llegó -> atendida. Una franja recuperada de 30 minutos. Un valor supuesto de $50.000 por consulta representa $50.000 brutos potenciales, no una tarifa ni ingreso real.
- Pruebas de concurrencia, restricciones de integridad, idempotencia, elegibilidad, estado esperado y protección de registros.
- Nueva prueba: dos navegadores independientes, oferta registrada en el primero, el segundo no cambia; nueva demo vuelve al reloj de referencia y conserva la auditoría anterior. Cookie desconocida no permite mutar una sesión existente.
- Validación de esta versión: 23 pruebas Python, incluidas las cinco oficiales, y 9 pruebas Node aprobadas en ejecución local con paquete original; modo ASGI sin sockets en Windows. La ejecución remota de GitHub Actions anterior falló sin registros disponibles. No se afirma que CI esté verde.

## Qué diferencia la solución
| Aspecto | Evaluación interna |
|---|---|
| Cumplimiento | Foco en las siete reglas y casos oficiales, orden explicable sin caja negra. |
| Operación | Lista ordenada, auditoría de ofertas, continuidad del contacto y recordatorios focalizados. |
| Impacto | Se diferencia reserva de atención efectiva; no se confunde valor bruto supuesto con ahorro realizado. |
| Evaluabilidad | Demo independiente por navegador, guía CA1–CA5, pruebas reproducibles y API documentada. |
| Viabilidad | Python, FastAPI, SQLite y frontend sin compilación; integración hospitalaria no incluida. |
| Seguridad | Datos sintéticos, validaciones, transacciones. No se implementa identidad institucional ni controles de producción. |

## Riesgos y siguientes pasos
1. Validar el efecto con un piloto supervisado. Comparar tasas de recuperación y tiempos de gestión contra un período base por centro/especialidad, con denominadores explícitos.
2. Validar ingresos incrementales, costos variables y costo-hora con finanzas. No se puede estimar ROI observado con estos CSV.
3. Integrar con agenda clínica autorizada, establecer identidad institucional, roles, respaldos, registro duradero, políticas de retención y monitoreo.
4. Render Free es efímero, tiene arranque en frío y límites de demo. Las copias no se eliminan durante la instancia; se admiten 256. No se exponen datos reales.
5. Confirmar visibilidad del repositorio con las bases de la competencia y acceso de los evaluadores; no modificar permisos ni publicar datos sin autorización.

**Conclusión:** propuesta competitiva por cumplimiento y demostrabilidad, sin prometer que ganará ni que el impacto ficticio será observado en producción.
