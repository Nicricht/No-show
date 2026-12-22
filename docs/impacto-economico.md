# Impacto operacional y económico

## Alcance

El panel de jefatura presenta cupos liberados, reasignados, recuperados, pérdidas, tiempo recuperado y una estimación bruta opcional. Las reglas R1–R7 siguen siendo prioritarias. No se agregan tablas financieras ni un simulador separado. Los datos del desafío no incluyen ingresos, márgenes ni tiempos administrativos validados.

## Indicadores y criterios

| Indicador | Definición |
|---|---|
| Liberados | Franjas únicas con al menos una cancelación elegible por R2. |
| Reasignados | Franjas con al menos una reserva de reemplazo, incluso si luego falla. |
| Recuperados | Franjas con una cita de reemplazo efectivamente atendida. |
| Perdidos | Franjas finalizadas sin atención de reemplazo. |
| Pendientes | Franjas liberadas aún sin resultado final, incluidas reservas pendientes de asistencia. |
| Tiempo recuperado | Suma de la duración por franja recuperada, una sola vez. |
| Tasa de recuperación | Recuperados / (recuperados + perdidos), sin franjas pendientes. Si el denominador es 0, no aplica. |
| Ingreso bruto potencial | Atenciones recuperadas × valor promedio por consulta supuesto en CLP. |

El valor unitario se introduce manualmente y no se persiste. Si falta, se omite la estimación. Se exige un entero no negativo. No estimamos ganancia, ahorro salarial ni retorno de inversión sin costos y evidencia causal. La prioridad clínica de la lista permanece independiente del valor de las consultas.

## Integración pendiente con agenda y API

El repositorio no contenía aplicación ni API al crear este componente. La demostración usa ocho franjas ficticias propias, sin datos del paquete. El módulo panel/indicadores.mjs es reutilizable desde una interfaz futura (incluido React).

El adaptador futuro consultará las tablas de franja, cita, evento_cita y oferta. Debe filtrar por centro y rango de inicio, comprobar la elegibilidad R2 y agrupar por franja_id. Por cada franja liberada entregará exactamente una fila:

- id (string), identificador único estable.
- duracionMin (entero positivo).
- estado: pendiente, reasignada, recuperada o perdida.
- reasignadaAlgunaVez (booleano), verdadero si hubo una reserva de reemplazo en cualquier ciclo.
- motivo (solo para perdida), uno de los códigos del módulo.

Una franja con varias ofertas o liberaciones se cuenta una sola vez. La clasificación de finalización considera el corte de datos y el estado real de atención. Un reemplazo atendido confirmado se considera resuelto. Si el horario todavía está pendiente de resolución, no debe clasificarse como pérdida. Motivos se derivarán de eventos o se informarán como sin_determinar, sin inferir motivos personales. Las cancelaciones iniciales sin evento auditable se reportarán por separado y no se computarán automáticamente como liberaciones medidas. Las inasistencias originales y cancelaciones tardías tampoco pertenecen al denominador de R2; se mostrarán por separado en la futura agenda.

## Demostración y pruebas

Desde la raíz del repositorio, con Python 3:

```bash
python -m http.server 8000 --bind 127.0.0.1
```

Abrir http://127.0.0.1:8000/panel/ (en Codespaces, abrir el puerto reenviado 8000). El campo de valor por consulta se inicia vacío. Con 35.000 CLP, el ejemplo de cuatro reemplazos atendidos resulta en 140.000 CLP potenciales (135 minutos recuperados). La interfaz no se conecta a datos reales ni crea reservas.

Pruebas con Node.js 20 o posterior:

```bash
node --test panel/indicadores.test.mjs
```

Se prueban estados, duplicados, suma de minutos, denominador cero y validación de CLP. Las pruebas de concurrencia, CA1–CA5 y la consulta de datos persistentes corresponden al futuro sistema integrado. Se utilizó IA como asistencia de diseño y escritura del componente.
