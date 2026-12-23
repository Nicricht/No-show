# No-Show · Recuperación de cupos ambulatorios

Aplicación demostrativa para la secretaria de admisión y la jefa de un centro médico. Gestiona estados de citas, recupera cancelaciones oportunas con una lista de espera explicable, preserva las ofertas y mide la capacidad recuperada. Los datos son ficticios.

**Demo pública:** https://no-show-uc-christus.onrender.com/ (Render Free, almacenamiento efímero y posible arranque en frío).

## Ejecutar en Codespaces o en local

Requisitos: Python 3.11+ con SQLite 3.37+ (tablas STRICT), navegador y el paquete oficial del desafío. Node.js 20+ solo para las pruebas del panel. No se requieren credenciales, frontend compilado ni servicios externos.

Desde la raíz del repositorio, instalar dependencias:

```bash
python -m pip install -r requirements.txt
```

Cargar el ZIP oficial entregado por UC CHRISTUS. Sustituir la ruta por la ubicación real del archivo, o indicar la carpeta descomprimida:

```bash
python -m app.import_data /ruta/a/problema-1.zip
```

La base se crea en data/no_show.sqlite3 (fuera de Git). Puede cambiarse mediante NOSHOW_DB. El importador valida los catálogos N231, IDs, estados, fechas y relaciones. Una segunda carga del mismo paquete no sobrescribe las acciones registradas. Para repetir una demostración desde cero, crear una base con otro nombre mediante NOSHOW_DB e importar allí. No eliminar la base existente.

Iniciar la aplicación:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Abrir http://localhost:8000/ o el puerto reenviado 8000 en Codespaces. La API se documenta automáticamente en /docs. Para ejecutar solo en el propio equipo, usar --host 127.0.0.1. Los operadores son ficticios; no publicar la instancia de demostración con información personal. El repositorio contiene `demo-data.zip`, copia del paquete ficticio usada únicamente para la demostración.

## Demostración sugerida

1. Abrir el sistema. La agenda comienza el 16-12-2026 y el reloj simulado a las 12:00 de ese día, como indica LEEME. Seleccionar secretaria.
2. Cambiar la fecha de agenda al 17-12-2026. La fecha consultada y el reloj son controles distintos.
3. Encontrar la cita CIT-0068 (Cardiología, 10:00) y cancelarla antes de las 09:00 del 17-12, o a esa hora exacta.
4. El cupo se libera. El primer candidato es PAC-022, por prioridad alta y antigüedad. Registrar la primera oferta. Si rechaza, se registra el rechazo y se abre la siguiente oferta para PAC-014.
5. Aceptar la segunda oferta. La cita cancelada permanece y se crea una nueva cita agendada con el mismo centro, box y horario. El nuevo tipo de consulta queda por determinar, porque la lista de espera no lo indica.
6. En Jefatura se observa una reasignación. Confirmar la nueva cita y, al avanzar el reloj a su hora, registrar llegada y atención: recién entonces se cuenta capacidad recuperada. Es posible introducir un valor supuesto por consulta en CLP.
7. Abrir la cita CIT-0049, PAC-052, del 16-12 a las 14:00. Aparece con riesgo por las dos inasistencias de su historial. En Recordatorios las citas futuras de personas con riesgo figuran primero.

## Pruebas

```bash
python -m unittest discover -s tests -v
node --test panel/indicadores.test.mjs web/fechas.test.mjs
```

Para ejecutar también los cinco criterios oficiales y los ejemplos del paquete:

```bash
NOSHOW_PACKAGE=/ruta/a/problema-1.zip python -m unittest discover -s tests -v
```

En PowerShell, asignar primero $env:NOSHOW_PACKAGE="C:\ruta\problema-1.zip" y ejecutar el comando Python. Sin esa variable las pruebas oficiales se omiten explícitamente; las pruebas sintéticas del dominio se ejecutan igualmente.

Si un entorno Windows restringe los sockets de loopback, usar $env:NOSHOW_SOCKETLESS_TEST="1" antes de ejecutar unittest. Esta opción utiliza TestClient con transporte ASGI en memoria y un selector de pruebas sin sockets. El modo por defecto se conserva para entornos normales.

## Arquitectura y reglas

- Interfaz web sin dependencias de compilación, servida por FastAPI.
- Dominio en app/service.py y persistencia SQLite en app/schema.sql. Nueve tablas de dominio (centro, paciente, especialidad, franja, cita, solicitud_espera, asistencia_historica, evento_cita y oferta), más una tabla técnica de configuración para reloj y huella de importación.
- Separación franja/cita: una franja representa la capacidad física y temporal; una cita representa la reserva de un paciente. Una sustitución conserva la cita cancelada.
- R1: máquina de estados validada por el dominio y un disparador de BD; verificación del estado esperado antes de modificar.
- R2: una transición registrada a cancelada libera cupo si la diferencia entre inicio y cancelación es al menos 60 minutos. Las inasistencias no liberan. Las cancelaciones de origen carecen de hora y se informan por separado.
- R3/R4: código N231 y centro, disponibilidad por intervalo, prioridad clínica y fecha de ingreso; desempate estable por identificador de solicitud. No se usa riesgo ni rentabilidad para ordenar la espera.
- R5: una oferta pendiente por ciclo. No repetir paciente en el mismo ciclo. Rechazo/no respuesta registra la respuesta y crea la siguiente oferta si hay candidato. La respuesta definitiva y el historial no se pueden editar ni borrar por API; disparadores impiden modificaciones incompatibles. Aceptar revalida elegibilidad y crea una reserva atómica. Repetir la misma respuesta no duplica la reserva.
- R6: unicidad centro/box/inicio, detección de solapamientos de box y profesional y de paciente en la inserción. Transacciones de escritura inmediata y unicidad de cita no cancelada por franja.
- R7: cuenta ausencias durante los 90 días naturales anteriores al día de referencia, incluyendo el límite inicial y excluyendo el día de referencia. Para la agenda se toma el día consultado; para recordatorios, el reloj de simulación. Se combinan el histórico y la agenda del paquete, cuyas fechas no se solapan.
- Indicadores: el módulo de cálculo de feature/indicadores-economicos se reutiliza directamente; la API aporta una fila por franja liberada. Reasignación, recuperación efectiva y estimación económica están diferenciadas.

Los horarios se almacenan como texto ISO de hora local de Chile con segundos, formato ordenable y apropiado para el período fijo de tres días. No se simulan cambios de zona horaria. El reloj se conserva en la base y no puede retroceder. En producción migrar a tiempos con zona, claves institucionales, permisos reales, respaldos y controles de acceso adecuados.

## Qué se dejó fuera

Login real, mensajería o llamadas reales, integración con ficha clínica, ML predictivo y sobreagenda. El tipo de consulta de reemplazo no se inventa. Las cinco cancelaciones ya presentes en la agenda se mantienen como cancelaciones sin hora auditable; no cuentan como eventos nuevos. Se preservan las observaciones históricas repetidas como filas diferenciadas porque no traen una clave fuente. El contacto es simulado manualmente y los recordatorios son una lista priorizada.

La estimación económica usa un valor hipotético introducido por el usuario. No se registra facturación, utilidad ni ahorro observado. Una sola API con SQLite y disco persistente es suficiente para esta demo; para un piloto con varias instancias o datos reales son necesarios autenticación, políticas de acceso, pruebas de capacidad y autorización institucional.

## Uso y validación de IA

Se utilizó IA para analizar el enunciado, diseñar el modelo, implementar la API y la interfaz, generar pruebas automatizadas y revisar la consistencia. Las reglas y el orden se compararon con los CSV y ejemplos JSON, y se ejecutaron 23 pruebas de dominio y API mediante FastAPI TestClient con transporte ASGI en memoria, incluidas CA1–CA5 y los ejemplos del ZIP, y nueve pruebas Node de indicadores y formato de fechas. Se utilizó un bucle de eventos de prueba sin sockets debido a la restricción de loopback en Windows. GitHub Actions utiliza el modo estándar. La versión anterior se probó en navegador en Codespaces (CA1–CA5); el usuario confirmó que Render cargó la aplicación. La versión con fechas chilenas fue verificada en Render; los cambios de aislamiento se prueban adicionalmente en TestClient. Los datos del panel independiente de /panel/ son un ejemplo inventado y rotulado; el panel principal de Jefatura se alimenta de la API. Los resultados de las pruebas no demuestran eficacia clínica ni ahorro económico real.

Más información: [impacto económico](docs/impacto-economico.md), [modelo técnico](docs/modelo-mvp.md).

## Ajustes de entrega (22/12/2026)

- Pantalla y entradas en DD/MM/AAAA y hora de 24 horas, API y BD en ISO local. Se valida fecha y hora antes de enviar.
- Se permite llegada anticipada (recepción), pero no registrar atención antes del inicio de la cita. Es una validación operativa adicional a R1; se conserva la validación de inasistencia.
- Jefatura muestra la distribución de franjas por recuperadas, pendientes y perdidas, sin duplicar conteos ni inventar ingresos. El valor en CLP es supuesto por el operador.
- La guía CA1–CA5 está disponible en la interfaz y se ejecutan también las pruebas del paquete incluido en CI. La última ejecución remota anterior falló sin registros disponibles; no se atribuye a una causa no verificada.
- Para ejecutar el modo público localmente: `bash start-render.sh`, que importa una semilla independiente y activa sesiones. Para repetir el modo local tradicional, elegir una nueva ruta NOSHOW_DB e importar el ZIP antes de iniciar Uvicorn. En Render se activa una copia independiente por navegador y se puede comenzar otra con Nueva demostración. No se borra el archivo previo; el disco de Render Free sigue siendo efímero y no es adecuado para datos reales.

## Demo reproducible para el jurado

La URL pública utiliza una copia SQLite por navegador, a partir del paquete ficticio de origen. El reloj, citas, ofertas e indicadores no se comparten entre visitantes; **Nueva demostración** crea otra copia sin borrar ni tocar las anteriores. La semilla no recibe escrituras de la API. La cookie aleatoria es HttpOnly, SameSite Strict y Secure en Render; dura 24 horas. Por capacidad se admiten hasta 256 copias por instancia, incluidas las anteriores; no se eliminan automáticamente. El disco gratuito es efímero. No es un mecanismo de autenticación ni una instalación de producción; sin datos reales. API en modo aislado: primero GET /api/config y conservar la cookie; POST /api/demo/nueva inicia otra copia. El modo local estándar sigue utilizando la base configurada directamente.

## Cómo medir valor en un piloto real

- Capacidad: minutos de reemplazos **atendidos**, no reservas ni ofertas, divididos por 60 para obtener horas recuperadas.
- Conversión: recuperados / (recuperados + perdidos), excluye casos todavía pendientes. Comparar con un período base equivalente de cada especialidad y centro.
- Ingreso bruto potencial: consultas recuperadas multiplicadas por el valor supuesto; no confundir con facturación, margen ni ahorro realizado. Para medir ingreso incremental real se requieren registros de facturación y un comparador histórico válido.
- Trabajo administrativo: registrar minutos de búsqueda y contacto antes y después, por especialidad; multiplicar la diferencia por el costo-hora institucional validado. No se dispone de estos valores en el desafío.
- Beneficio asistencial: medir reducción observada del tiempo de espera y vigilar la distribución por prioridad clínica; ninguna decisión automática reemplaza al personal clínico.

Los resultados CA1–CA2 demuestran trazabilidad y recuperación potencial, no un ROI observado. Antes de un piloto real hacen falta control de acceso institucional, persistencia y respaldos, integración autorizada y evaluación de impacto con datos aprobados.

[Vea la revisión crítica y los resultados reproducibles](docs/evaluacion-jurado.md).
