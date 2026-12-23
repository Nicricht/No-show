# Modelo físico y flujo MVP

## Entidades

| Tabla | PK | Relaciones |
|---|---|---|
| centro | id | Referencia en franja y solicitud |
| paciente | id | Cita, espera e historial |
| especialidad | codigo | Franja y espera |
| franja | id | Centro, especialidad |
| cita | id | Franja, paciente, oferta de origen opcional |
| solicitud_espera | id | Paciente, centro, especialidad |
| asistencia_historica | id | Paciente |
| evento_cita | id | Cita |
| oferta | id | Evento, solicitud |

La configuración técnica contiene únicamente la fecha simulada, huella del lote y recuentos de importación. No hay tablas financieras. El esquema ejecutable y los índices están en app/schema.sql.

## Integridad y consistencia

Las operaciones de agenda, ofertas y respuestas se serializan mediante BEGIN IMMEDIATE y la API valida el estado vigente. Los índices parciales limitan una cita no cancelada por franja, una oferta pendiente/aceptada por ciclo y una aceptación por solicitud. Las claves foráneas se activan por conexión. Los horarios de origen son inmutables en la API. Las ofertas y cambios de estado se preservan. Los campos de oferta, respuesta y operador se registran en la misma unidad de trabajo.

## Trazabilidad

| Regla | Componente |
|---|---|
| R1 | change_state y disparador cita_transicion |
| R2 | recoverable y releases |
| R3, R4 | candidates |
| R5 | create_offer, respond, índices y disparadores |
| R6 | Índices de franja/cita, disparadores de intervalos y transacción |
| R7 | risk_count, agenda, recordatorios |

Los archivos de origen no se modifican ni se almacenan en Git. El importador lee los catálogos N231 v1.0.0 entregados, conserva los códigos de centro (DEIS ficticios), aplica CEN-01 conforme al LEEME y rechaza la mezcla de paquetes en una misma base.

La prueba CA2 registra dos ofertas sin inventar una aceptación. La tasa sobre finalizadas excluye pendientes. Se agrupa por ID de franja para evitar contar el mismo tiempo varias veces; se distingue el número de eventos de liberación de los bloques de capacidad.

## Consultas de la API

| Método y ruta | Acción |
|---|---|
| GET /api/config | Centros, profesionales, boxes, reloj y operadores |
| POST /api/reloj | Avanzar referencia de demostración |
| GET /api/agenda | Citas por fecha y filtros |
| POST /api/citas/{id}/estado | Transición validada |
| GET /api/citas/{id}/eventos | Historial |
| GET /api/cupos | Liberaciones auditadas |
| GET /api/cupos/{id} | Detalle, ranking y ofertas |
| POST /api/cupos/{id}/ofertas | Registrar siguiente contacto |
| POST /api/ofertas/{id}/respuesta | Resultado y posible reemplazo |
| GET /api/indicadores | Filas agregables e indicadores complementarios |
| GET /api/recordatorios | Citas futuras ordenadas por riesgo y hora |

Los endpoints son de demostración y no deben recibir datos clínicos reales.
