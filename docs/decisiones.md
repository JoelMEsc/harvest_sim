# Registro de decisiones de diseño

Anota aquí cada decisión que no esté cubierta por [la especificación](especificacion_primera_entrega.md), o cada cambio al contrato de interfaces (§10 de la especificación).

Formato por entrada:

```
## AAAA-MM-DD — Título corto
- **Quién:** nombre (bloque)
- **Decisión:** qué se decidió
- **Alternativa considerada:** qué otra opción había
- **Por qué se descartó:** razón
- **Afecta a:** bloques o archivos
```

---

<!-- Agrega las entradas debajo, la más reciente al final -->

## 2026-11-15 — Formato del trace v2.0: log de cambios por tick (reemplaza la entrada provisional del 2026-11-14)
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos)
- **Decisión:**
  1. `trace.json` v2.0: primer nivel estático (`schema_version`, `meta`, `config`, `mundo`, `agentes`), más `ticks` y `metricas`.
  2. `ticks` es un **arreglo** ordenado por tick, solo con los ticks que tienen cambios (el 0 siempre aparece); `meta.total_ticks` da el último tick.
  3. Cada tick lleva una **lista cronológica de eventos tipados** (`AGENTE`, `CELDA_COSECHADA`, `DEPOSITO`, `BLOQUEO`, `MENSAJE_ENVIADO`, `MENSAJE_ENTREGADO`) con orden fijo por categoría.
  4. Los mensajes van **dentro de los ticks** como eventos (no en una lista aparte) y además se imprimen por consola con `logging` (§6.3 de la especificación).
  5. ~~`intencion.celdas` por tick~~ **REEMPLAZADA** por la entrada siguiente: el log no guarda rutas ni intenciones.
  6. **Checksum por tick** (sobre `{tick, cambios}` en JSON canónico).
  7. El log guarda **hechos con valores nuevos explícitos** y todo lo derivado ya calculado (orientación, totales). Colores, sprites y animación son decisión de la herramienta de visualización.
  8. Versión **2.0**: es incompatible con el esquema v1.0 de la propuesta (un registro por agente en cada tick); los campos `pose`, `estado` y `carga` de v1.0 se conservan dentro de `AGENTE.set`; `intencion` y `objetivo` salen (ver la entrada siguiente).
  9. El archivo se escribe con orden de inserción fijo (no `sort_keys`); el orden canónico se usa solo en el checksum.
- **Alternativas consideradas:** foto completa de agentes y mapa en cada tick (v1.0); agentes completos por tick y solo el mapa por cambios (primera versión del 2026-11-14); `ticks` como diccionario con claves de texto; diccionarios por entidad dentro de cada tick; lista de mensajes aparte; `intencion.celdas` como ruta completa fijada una sola vez; checksum por registro de agente.
- **Por qué se descartaron:** la foto por tick crece como ticks × celdas; el híbrido deja al visor deduciendo el estado del mapa; con `ticks` como diccionario las claves (texto) se ordenan mal al escribir con claves ordenadas (`"10"` antes que `"2"`) y Unity (`JsonUtility`) no lee diccionarios con claves dinámicas; los diccionarios por entidad no admiten dos cambios del mismo agente ni dos mensajes en un tick, y pierden el orden; una lista de mensajes aparte duplica la fuente de verdad; la ruta completa fijada una vez obliga al visor a derivar la ruta restante a partir de la pose (lógica en el visor); el checksum por agente repite huellas en cada registro.
- **Afecta a:** Carlos (`Mundo.descripcion`, `drenar_eventos`), Emilio (`Buzon.drenar_eventos`; `registro()` de la cosechadora), Oswaldo (`registro()` del carro), Joel (`TraceBuilder`, `reconstruir`, métricas), Giovanni (visor y CLI), Ilan (tests).

## 2026-11-15 — El log guarda solo cambios explícitos: se quitan `intencion` y `objetivo` y se agrega `BLOQUEO` (corrige la decisión 5 de la entrada anterior)
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos)
- **Decisión:**
  1. `AGENTE.set` solo lleva `pose`, `estado` y `carga`.
  2. Se quitan `intencion` (acción y celdas) y `objetivo`: el `estado` ya indica a dónde va el agente (`YENDO_A_BODEGA`, `REGRESANDO_A_BASE`…).
  3. Un bloqueo (el agente esperó por una celda ocupada) es un hecho y se registra como evento `BLOQUEO` (`mundo.registrar_bloqueo(agent_id)`); `ticks_bloqueados` cuenta esos eventos.
  4. Criterio general: al log entra solo lo que es un hecho explícito de lo que cambió; nunca algo que el visor tenga que interpretar según el algoritmo del agente.
- **Alternativa considerada:** guardar `intencion.celdas` (próximas celdas en cada tick, o la ruta completa una sola vez) y guardar `intencion.accion` y `objetivo`.
- **Por qué se descartó:** rutas e intenciones dependen del algoritmo (BFS hoy, otro mañana); si estuvieran en el log, el visor tendría que interpretarlas y habría que cambiarlo cada vez que cambie el agente, y la lógica quedaría repartida entre Python y el visor (la propuesta dice que el visor solo reproduce y no decide). Además, repetir en cada tick lo que falta por recorrer es ineficiente: el progreso se expresa con `CELDA_COSECHADA`, como máximo n × m eventos porque una celda no se cosecha dos veces. Una función en el visor sería más compacta, pero repartiría la lógica.
- **Afecta a:** Carlos (`Mundo.registrar_bloqueo`), Emilio y Oswaldo (`registro()` sin `intencion` ni `objetivo`; llamar a `registrar_bloqueo`), Joel (`TraceBuilder`, métricas), Giovanni (visor), Ilan (tests).

## 2026-11-15 — Métricas calculadas desde el log: una por cada variable en juego
- **Estado:** DECIDIDO (revisable cuando cambien las funciones de costo o se agregue el combustible).
- **Quién:** Joel (Datos)
- **Decisión:** todas las métricas se calculan solo desde el `trace.json` (reconstruyendo el estado de cada tick) y hay una por cada variable en juego, para ver el efecto de modificar las funciones de costo sin perder información. Se cuentan los ticks 0..`total_ticks` (ambos incluidos). Definiciones:
  - Tiempo: `tiempo_completacion` = `total_ticks`; `tick_fin_cosecha` = tick del último `TRANSFERENCIA_TERMINADA` enviado (`null` si no hay); `tiempo_ocioso_cosechadora` = ticks en `LLENA_ESPERANDO`; `tiempo_transfiriendo`; `porcentaje_ocioso` = ticks ociosos entre los ticks totales (%); `ticks_por_estado` = ticks de cada agente en cada estado; `espera_por_ciclo` = largo de cada racha consecutiva de `LLENA_ESPERANDO`.
  - Movimiento: `distancia_*` = ticks en que cambió la celda (x, y) del agente (girar sin cambiar de celda no cuenta); `colisiones` = ticks (no pares) con dos agentes en la misma celda o intercambiando posiciones; `ticks_bloqueados` = eventos `BLOQUEO` por agente.
  - Distancia cosechadora–carro: distancia Manhattan por tick; se resume con `_promedio`, `_minima` y `_maxima`.
  - Coordinación: `num_ciclos` = mensajes `LLENA` enviados; `mensajes_enviados` por tipo; `utilizacion_carro` = ticks con el carro fuera de `EN_BASE` entre el total (4 decimales).
  - Grano: `grano_cosechado_total`, `grano_total_entregado` (suma de los `DEPOSITO`), `grano_esperado_total` = `ancho × (alto − 1) × grano_por_celda` y `porcentaje_entregado` (entregado entre esperado, %).
  - Series por tick (`series_temporales`, para las gráficas, no se guardan en el trace): ocioso acumulado, distancia cosechadora–carro, cargas de ambos, grano cosechado acumulado, grano en la bodega y bloqueos acumulados.
  - Pendiente: combustible (todavía no está en el trace).
- **Alternativa considerada:** promedio del ocioso por ciclo o entre corridas; distancia solo por ciclo, en el momento del aviso `LLENA`; calcular las métricas dentro de la simulación; contar pares de colisión; contar solo los ticks que aparecen en el archivo.
- **Por qué se descartó:** se prefiere ver el ocioso acumulado en el tiempo (la curva muestra el total hasta cada tick) y la distancia por tick; las métricas deben poder recalcularse desde el log para ser verificables; los ticks omitidos también cuentan.
- **Afecta a:** Joel (`calcular_metricas`, `series_temporales`); el resto del equipo solo las lee del `trace.json` (clave `metricas`).

## 2026-11-16 — Formato del trace 2.1: obstáculos, clases de la ontología y performativa (solo agrega campos a la 2.0)
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos)
- **Decisión:**
  1. `mundo.obstaculos`: lista ordenada de celdas `[x, y]` con obstáculo, ya expandida (vacía en esta entrega). La genera `Mundo.descripcion()`.
  2. Clases de la ontología del curso ([docs/ontologia.md](ontologia.md)): `meta.clase = "AccountabilityRecord"`, `agentes[].clase = "AutonomousAgriculturalRobot"` (el `tipo` sigue siendo el rol) y `mundo.clase_celdas = "SemanticMapCell"`. Las pone `TraceBuilder`: nadie las escribe a mano.
  3. `MENSAJE_ENVIADO.performativa`: el acto comunicativo (KQML / FIPA-ACL). `LLENA` → `request`, `TRANSFERENCIA_TERMINADA` → `inform`. La pone el `Buzon` con `datos.formato.PERFORMATIVAS`.
  4. El archivo se escribe con el primer nivel indentado (coordenadas en una línea) y **cada tick en una sola línea**: pesa la mitad y sigue siendo reproducible byte a byte.
  5. El validador acepta cualquier `tipo` de agente (texto no vacío), recibe `retraso_maximo` (default 1) para la entrega de mensajes y devuelve avisos, aparte de los errores, para estados que no están en el vocabulario.
- **Alternativa considerada:** dejar la ontología solo en el reporte; deducir la performativa en Datos; mantener `indent=2` en todo el archivo.
- **Por qué se descartó:** la rúbrica del curso pide las clases «en el diseño y en los logs»; la performativa es una decisión de quien envía el mensaje, no algo que el log deba adivinar; con `indent=2` cada coordenada ocupa 4 líneas (1,46 MB contra 0,73 MB en un campo de 640 celdas).
- **Afecta a:** Carlos (`descripcion()` con `obstaculos`), Emilio (`performativa` en el `Buzon`), Giovanni (visor: dibujar obstáculos), Ilan (pruebas), Joel (formato, validador, generador).

## 2026-11-16 — Métricas para cualquier número de agentes: promedio por defecto y detalle por agente
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos)
- **Decisión:**
  1. Magnitudes de cada agente (tiempo ocioso, % ocioso, tiempo transfiriendo, distancia recorrida, utilización del carro): el nivel superior de `metricas` lleva el **promedio entre los agentes de ese tipo**; el detalle de cada agente va en `metricas["por_agente"][agent_id]` (incluye `ticks_por_estado` y `espera_por_ciclo`).
  2. Magnitudes del sistema (completación, fin de la cosecha, distancia total, bloqueos, colisiones, ciclos, mensajes, grano): un solo valor total. `ticks_bloqueados` pasa de diccionario por agente a total (el detalle está en `por_agente`).
  3. `espera_promedio_por_ciclo` reemplaza a la lista `espera_por_ciclo` del nivel superior (la lista queda por agente).
  4. Distancia cosechadora–carro: para cada cosechadora, en cada tick, la distancia Manhattan al **carro más cercano**; promedio, mínima y máxima sobre todas las cosechadoras y ticks.
  5. Un promedio que da entero se guarda como entero (`23`, no `23.0`); los demás, con 4 decimales.
  6. Series por tick: ocio acumulado y distancia al carro, promedio por cosechadora; grano cosechado, en tránsito (suma de cargas) y en la bodega; bloqueos; y `por_agente` con las series de cada uno.
  7. Rendimiento: métricas, series y gráficas leen de una sola pasada por el trace (`linea_de_tiempo`), sin copiar el estado en cada tick (de 2,34 s a 0,009 s en un campo de 640 celdas).
- **Alternativa considerada:** sumar entre agentes; tomar el primer agente de cada tipo (lo que hacía la versión anterior); distancia al primer carro.
- **Por qué se descartó:** la suma crece con el número de agentes y no permite comparar escenarios con distinta flota; el primer agente ignora a los demás; con varios carros, el relevante es el más cercano.
- **Afecta a:** Joel (métricas, gráficas, tabla); el resto lee `metricas` del trace.

## 2026-11-16 — Campo, obstáculos y grano esperado: una sola fórmula
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos), con Carlos (Mundo) como usuario
- **Decisión:**
  1. Fórmula única (`harvest_sim/datos/campo.py`): `celdas_de_campo(mundo)` = celdas con `0 ≤ x < ancho` y `1 ≤ y < alto`, menos los obstáculos; `grano_esperado(mundo)` = celdas de campo × `grano_por_celda`. La usan las métricas, las gráficas, el validador, `Mundo.grano_total` y las pruebas de integración.
  2. Sección nueva de la configuración: `"obstaculos": {"celdas": [[x, y], ...], "regiones": [{"inicio": [x, y], "tamano": [ancho, alto]}, ...]}`, vacía en los tres escenarios.
  3. `expandir_obstaculos(seccion, ancho, alto)` valida y expande: enteros; dentro del mapa (regiones completas); tamaño ≥ 1; nada en la fila 0 (servicio); todo el campo libre alcanzable desde la bodega. Devuelve la lista ordenada para `mundo.obstaculos`.
  4. En esta entrega la simulación **no** recorre obstáculos: `cargar_config` los valida y, si la lista no está vacía, falla con «obstáculos aún no soportados» (igual que `num_carros` ≠ 1). El generador de ejemplo también los rechaza.
- **Alternativa considerada:** que cada configuración declare su total esperado; escribir la fórmula en cada módulo; soportar obstáculos ya en la serpentina y en las rutas.
- **Por qué se descartó:** un total escrito a mano se desincroniza del mapa; la fórmula repetida estaba en dos lugares y no consideraba obstáculos; recorrerlos exige cambiar la serpentina y las rutas, que no cabe antes del martes (el §1 de la especificación los deja fuera).
- **Afecta a:** Carlos (`config.py`, `Mundo`, JSON de escenarios), Ilan (`test_config.py`), Joel.

## 2026-11-16 — Gráficas finales y experimentos
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos)
- **Decisión:**
  1. Por corrida, 6 gráficas, cada una responde una pregunta distinta: línea de tiempo de estados, ocio acumulado, distancia al carro más cercano, **flujo del grano** (en la bodega + en tránsito = cosechado, contra el esperado; reemplaza a «carga de la cosechadora» y a «grano cosechado y en la bodega», que repetían datos), mapa de calor de la espera y mapa de calor del tráfico. Con varios agentes muestran promedios; `--agente <id>` muestra una cosechadora.
  2. Comparación entre escenarios con 6 indicadores: completación, ocio por cosechadora, distancia total, distancia media cosechadora–carro, utilización del carro y bloqueos. Salen «fin de la cosecha» (casi igual a la completación), «% ocioso» (la misma cifra normalizada) y «% entregado» (siempre 100 en una corrida completa); los tres siguen en la tabla.
  3. Ejecutor de experimentos (`tools/correr_experimento.py`, JSON en `config/experimentos/`): escenarios × barrido de parámetros × repeticiones (seed + r), con resultados por corrida, resumen con media, desviación estándar e IC 95 % (t de Student) y gráfica de sensibilidad. Con la simulación determinista, el resumen indica «sin variación».
- **Alternativa considerada:** conservar las 5 gráficas y los 8 paneles anteriores; correr los experimentos a mano.
- **Por qué se descartó:** había pares de gráficas y paneles con la misma información; la rúbrica nueva pide variar parámetros, repetir corridas y recomienda mapas de calor.
- **Afecta a:** Joel; Giovanni (el dashboard usa estas imágenes); Ilan (`scripts/correr_todos.sh`).

## 2026-11-17 — Rutas: casos de borde no especificados
- **Estado:** DECIDIDO.
- **Quién:** Oswaldo (Rutas)
- **Decisión:**
  1. `bfs` devuelve `None` si el destino está en `bloqueadas` (por ejemplo, ocupado por otro agente): el agente espera en vez de intentar entrar.
  2. `elegir_celda_objetivo` mide las distancias con la celda de la cosechadora (`objetivo`) como bloqueada, y entiende «salvo que sea la única opción» como «la única **alcanzable**»: si ninguna vecina fuera de `evitar` tiene ruta, usa la mejor de `evitar`.
  3. `siguiente_paso` recalcula con BFS si la ruta viene vacía o si su primera celda ya no es vecina de `pos` (ruta vieja); si `pos == destino` devuelve `(None, [])`, que no es un bloqueo (el agente debe revisar si llegó antes de pedir el paso). Nunca modifica la lista `ruta` que recibe.
- **Alternativa considerada:** dejar que `bfs` entre a un destino bloqueado; excluir `evitar` aunque las demás vecinas sean inalcanzables; confiar en que la ruta siempre esté al día.
- **Por qué se descartó:** entrar a un destino ocupado rompería R3; excluir la única vecina alcanzable dejaría al carro sin objetivo; una ruta vieja haría que el agente «saltara» (R2).
- **Afecta a:** Carlos (`Mundo.ruta_bfs`), Emilio (cosechadora), Oswaldo (carro).

## 2026-11-17 — Carro: tiempos, tasa de descarga y mensajes apartados
- **Estado:** DECIDIDO.
- **Quién:** Oswaldo (Carro)
- **Decisión:**
  1. En los estados de viaje, el carro da su paso y, si con ese paso llegó, cambia de estado en el mismo tick (`ESPERANDO_TRANSFERENCIA`, `DESCARGANDO` o `EN_BASE`), igual que el simulador de referencia (`tools/generar_trace_ejemplo.py`). Las transiciones que salen de `EN_BASE`, `ESPERANDO_TRANSFERENCIA` y `DESCARGANDO` no incluyen movimiento.
  2. `Carro(agent_id, capacidad, tasa_descarga=None)`: si no se pasa la tasa, se lee de `mundo.config.tasa_descarga` al entrar a `DESCARGANDO` (la cosechadora lee `mundo.config.tasa_transferencia`). **Requiere** que `Mundo` guarde `self.config = config`, o que `simulacion` pase las tasas al crear los agentes.
  3. Si en `ESPERANDO_TRANSFERENCIA` sale un `LLENA` de la fila (el buzón no permite ver sin sacar), el carro lo aparta y lo atiende primero al volver a `EN_BASE`; nunca se descarta.
  4. `carro.duracion_descarga` usa la misma fórmula que `mundo.duracion_ticks` (§4.3), porque en `development` esa función aún es esqueleto; se puede sustituir cuando llegue `mundo.py`.
- **Alternativa considerada:** cambiar de estado un tick después de llegar; pasar la tasa solo por constructor; ignorar mensajes que no sean `TRANSFERENCIA_TERMINADA` mientras espera.
- **Por qué se descartó:** el tick extra no aporta nada y desalinea los traces con el simulador de referencia; `simulacion.py` ya crea el carro sin tasa; ignorar un `LLENA` rompería la regla del carro ocupado.
- **Afecta a:** Carlos (`Mundo.config` o constructor en `simulacion.py`), Emilio (misma convención de `mundo.config`), Joel (métricas de duración).

## 2026-11-17 — Integración de la entrega: el mundo expone su configuración y se activan todas las pruebas
- **Estado:** DECIDIDO.
- **Quién:** Joel (integración, con el acuerdo del equipo de integrar sin revisión de PR)
- **Decisión:**
  1. `Mundo` guarda la configuración en `mundo.config`. La cosechadora y el carro leen de ahí `tasa_transferencia` y `tasa_descarga`; sin esto la simulación fallaba en la primera transferencia. Queda en el contrato (§10 de la especificación).
  2. Se quitan todos los `skip`: las pruebas de mundo, configuración e integración corren contra la simulación real (230 pruebas).
  3. `scripts/correr_todos.sh` exporta los cuadros del visor antes de armar el dashboard, para que el panel del entorno tenga imágenes.
  4. El error de obstáculos fuera del mapa dice «fuera del mapa», como espera `test_config.py`.
  5. El README se reescribe como documento global del proyecto (antes, una rama lo regresaba al del esqueleto y otra lo ampliaba).
- **Alternativa considerada:** pasar las tasas a los constructores de los agentes desde `simulacion.py`.
- **Por qué se descartó:** los dos agentes ya estaban escritos y probados leyendo `mundo.config`; exponerla en el mundo es una línea y no cambia sus pruebas.
- **Afecta a:** Carlos (`mundo.py`), Emilio y Oswaldo (lectura de las tasas), Ilan (pruebas y script), Joel.

## 2026-11-23 — Plan de la segunda entrega: coordinación multiagente
- **Estado:** DECIDIDO (equipo, propuesta de Joel).
- **Quién:** Joel, con las respuestas del equipo
- **Decisión:**
  1. **Asignación por subasta (Contract Net):** la cosechadora es administradora y los carros contratistas (cfp → propose/refuse → accept/reject → inform). Se conserva el modo `directa` como línea base.
  2. **Despacho anticipado** por `umbral_aviso` (la cosechadora pide el carro antes de llenarse y el carro la acompaña), con dos variantes medibles por separado: `atender_desde_bodega` y `encadenar_servicios`. Cuatro estrategias: `base`, `subasta`, `anticipada`, `anticipada_plus`.
  3. **Rutas con reservas espacio-tiempo** (BFS en (celda, tick) con espera); una espera planeada no es `BLOQUEO`.
  4. **Obstáculos en la simulación** (franjas sin obstáculos, traslados con BFS); regla R10.
  5. **Aleatoriedad con semilla** en tres fuentes independientes: rendimiento por celda, duraciones y retraso de mensajes. Sin incertidumbre, idéntico a v0.1.
  6. **Combustible dentro de la simulación** (antes se calculaba desde el log y se retiró): consumo por celda y por tick encendido, recarga en la base, reserva de seguridad; campo `combustible` en el registro y evento `RECARGA`; regla R11.
  7. **Restricciones de seguridad registradas** con el evento `RESTRICCION` (IEEE 7007).
  8. **Costo J descompuesto con ablación** en lugar de aprendizaje por refuerzo.
  9. **Trace 2.2** (solo agrega campos); el validador acepta 2.1 y 2.2.
  10. **Unity sigue en su repositorio** (`harvest-simu-visualization`); se comunica con un **servidor FastAPI** en harvest_sim. WebGL, en la entrega final.
  11. **OpenClaw/NemoClaw** se evalúa en la entrega final (justificación en la especificación §15).
  12. Mismos roles; el reporte lo arma Joel. El plan no lleva fechas.
- **Alternativa considerada:** carro libre más cercano o fila global; seguir recalculando rutas ante celdas ocupadas; combustible solo desde el log; aprendizaje por refuerzo; traer Unity a este repositorio.
- **Por qué se descartó:** la subasta es un protocolo de comunicación entre agentes (tema del curso) y decide con información local de cada carro; recalcular provoca bloqueos mutuos en pasillos; el combustible debe influir en las decisiones para ser una restricción real; el aprendizaje por refuerzo no cabe con una línea base aún creciendo y la rúbrica acepta un costo descompuesto; Unity en otro repositorio mantiene ligero este y permite ciclos de trabajo separados.
- **Afecta a:** todos (ver `docs/especificacion_segunda_entrega.md` y `docs/equipo/`).

## 2026-11-23 — Rutas en el tiempo y carro contratista: casos no especificados
- **Estado:** DECIDIDO.
- **Quién:** Oswaldo (Rutas y carro)
- **Decisión:**
  1. **Convención de tiempo:** `(celda, t)` = dónde está el agente al final del tick `t`. En el paso del tick `t` se llama `rutas.bfs_tiempo(pos, destino, t − 1, ...)`; el primer elemento de la ruta es la celda del tick `t`. Cada agente reserva con `mundo.reservar` desde `(pos, t)`.
  2. **`bfs_tiempo` sin límite artificial:** después del horizonte los estados se colapsan a uno por celda (BFS normal), así que la búsqueda siempre termina y no corta rutas largas. Orden de expansión: esperar, N, E, S, O.
  3. **Llegada con permanencia:** solo se llega al destino si nadie más lo tiene reservado mientras el agente se queda (`permanencia`; `None` = todo el horizonte). En la bodega la permanencia es la descarga, y se reserva completa aunque pase del horizonte. Parámetro opcional de `bfs_tiempo` y `reservas_de_ruta`; la firma de la guía no cambia.
  4. **Reglas del carro para no esperarse para siempre:** primer paso nunca a una celda ocupada (R3 conservadora); compromiso con el plan vigente (solo lo cambia por uno que llegue antes); reserva hasta `tick + H + 1`; mientras descarga reserva también su salida; a los agentes quietos se les supone en su celda todo el horizonte; un carro encerrado le pide paso a un carro en viaje que esté en su camino (gana el id menor). Detalle en `docs/equipo/oswaldo/carro.md` §12.
  5. **Estimaciones deterministas:** el costo de la oferta y el combustible estimado usan `ceil(cantidad / tasa)`, no `mundo.duracion` (que sortea el extra aleatorio y cambiaría la secuencia del generador).
  6. **Encadenar con la capacidad, no con la carga anunciada:** con despacho anticipado la cosechadora sigue cosechando hasta llenarse.
  7. **Tipos de mensaje por texto:** el carro compara `tipo` por su valor (`"PROPUESTA"`, …) y crea los mensajes con `TipoMensaje(texto)`; no depende del orden en que se integren el buzón y el carro. Motivo extra de rechazo `"sin_ruta"` si la cosechadora es inalcanzable (no debería pasar).
  8. **`registro()`** agrega `combustible` solo cuando el mundo ya lo puso (`carro.combustible` no es `None`).
  9. **Limitación conocida:** con 3 carros o más, la bodega con una sola entrada (carro_1 estacionado en `(1, 0)`) puede dejar a dos carros esperándose; en la prueba de estrés pasó en 36 de 520 corridas con 3 carros y en 0 de 608 con 2. Los escenarios de la entrega usan como máximo 2 carros.
- **Alternativa considerada:** límite de `4 × (ancho + alto)` ticks; tratar la bodega como estacionamiento (quedarse todo el horizonte); replanear desde cero en cada tick; estimar con `mundo.duracion`; agregar los tipos de mensaje al enum desde la rama del carro.
- **Por qué se descartó:** el límite puede cortar rutas válidas; la bodega como estacionamiento y el replaneo sin compromiso producían esperas mutuas sin fin en la prueba de estrés (dos carros siguiéndose por un pasillo); `mundo.duracion` consume números aleatorios; el enum es de Emilio.
- **Afecta a:** Emilio (la cosechadora usa `bfs_tiempo` y `reservas_de_ruta` con la misma convención de tiempo, y debe reservar su celda cuando está quieta), Carlos (`mundo.reservar` debe reemplazar las reservas del agente desde el primer tick de la lista; `mundo.posicion` y `mundo.estado_de` para todos los ids del §3), Ilan (prueba del pasillo), Joel (`combustible` en el registro).

## 2026-11-24 — Datos de la segunda entrega: formato 2.2, métricas nuevas, comparación pareada y servidor
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos)
- **Decisión:**
  1. **Formato 2.2** en `datos/formato.py`: 7 tipos de mensaje con su performativa, claves obligatorias de cada payload (error si faltan), motivos de rechazo (`sin_capacidad`, `combustible`, `sin_ruta`) y reglas de `RESTRICCION`; un motivo o una regla desconocidos son **aviso**, no error. `combustible` en el registro es opcional (solo si la simulación lo modela). `CELDA_COSECHADA.cantidad` es opcional: si falta, se usa el rendimiento de la celda. El validador acepta 2.1 y 2.2 y toma el retraso máximo de mensajes de la configuración del trace.
  2. **Métricas nuevas** (al final, sin cambiar las de v0.1): `tiempo_ocioso_total`; combustible usado = inicial − final + recargado, comprado = inicial + recargado, recargas y mínimo (al final de cada tick); restricciones por regla y por agente; servicios, propuestas por servicio, rechazos por motivo y respuesta promedio (ticks desde la primera llamada de un servicio hasta que empieza su transferencia); servicios ganados por carro.
  3. **`num_ciclos`** pasa a contar transferencias terminadas: en la línea base es igual al número de `LLENA` y sigue siendo correcto con la subasta.
  4. **Costo J** = suma de peso · valor de cada término (tiempo, distancia, colisiones, ocio total, combustible usado, restricciones), con los pesos de `config.costo.pesos` o los por defecto; cada término se reporta por separado.
  5. **Comparación pareada por seed** contra `base`: diferencia estrategia − base seed por seed, IC 95 % con t de Student y veredicto (mejora, empeora, igual, no concluyente si el IC cruza el 0, informativa). **Ablación de J**: orden de las estrategias con cada término quitado.
  6. **Traces de ejemplo 2.2** escritos como guion (`tools/traces_ejemplo_22.py`), no extendiendo el generador.
  7. **Servidor FastAPI** con simulador inyectable y modo de ejemplo; dependencias fijas (fastapi 0.115.6, uvicorn 0.32.1, httpx 0.28.1).
- **Alternativa considerada:** `cantidad` obligatoria en 2.2; comparar medias sin emparejar; extender el generador con la subasta; contar `num_ciclos` como mensajes `LLENA`.
- **Por qué se descartó:** `cantidad` obligatoria rompía las corridas mientras `mundo.cosechar` no la envíe; sin emparejar, la variación entre seeds ensancha los intervalos; el generador duplicaría la lógica de Emilio y Oswaldo; con la subasta no hay `LLENA` y la métrica valdría 0.
- **Afecta a:** Emilio y Oswaldo (importar tipos y performativas de `datos.formato`), Carlos (`cantidad` y `combustible` opcionales), Mario Giovanni (traces de ejemplo, servidor, `ESTRATEGIAS`), Ilan (dependencias del CI).

## 2026-11-24 — Mundo de la segunda entrega: franjas, reservas, rendimiento y combustible
- **Estado:** DECIDIDO.
- **Quién:** Joel, en nombre de Carlos (Mundo).
- **Decisión:**
  1. **Secciones opcionales:** `cargar_config` exige solo los campos de la primera entrega. `politica`, `incertidumbre`, `combustible` y `costo` se completan con sus valores por defecto (también los dicts anidados) y rechazan las claves desconocidas. Los defectos de `politica` viven en `config.POLITICA_POR_DEFECTO`, y los pesos de J en `datos.metricas.PESOS_COSTO`, que es la única fuente.
  2. **Rendimiento por defecto = `grano_por_celda`.** La regla del múltiplo de la capacidad se exige solo con rendimiento fijo. La matriz `rendimiento` va en la descripción solo si alguna celda da distinto de `grano_por_celda`.
  3. **Franjas:** cada corte va después de la fila cuyo acumulado de celdas libres queda más cerca de k·N/m; en empate, la franja de arriba se queda con la fila. Resultados: D da 40/30 y E da 28/27. La serpentina usa la paridad global (fila impar: x creciente), así que con una cosechadora es la de v0.1. Nueva validación: `alto − 1 ≥ num_cosechadoras`.
  4. **Reservas:** `reservar` reemplaza las del agente desde el primer tick de la lista. Si otro ya tiene esa `(celda, tick)`, gana quien reservó primero (el orden del tick). `nuevo_tick` olvida las pasadas.
  5. **Recarga con los tanques por defecto:** los agentes recargan al volver a su base aunque el tanque sea enorme (la regla del §9 no distingue). A, B y C tienen ahora eventos `RECARGA` y `combustible` en el log, pero **ninguna métrica de v0.1 cambia** (`test_regresion`). Se corrigió en la especificación el texto «nunca recargan».
  6. **Buzón:** en esta rama, `ejecutar` crea `Buzon()`; el buzón con retraso llega con la parte de mensajes.
- **Alternativa considerada:** no registrar combustible cuando la sección falta; sobrescribir la reserva de otro agente; franjas por número de filas.
- **Por qué se descartó:** dos comportamientos según si la sección existe confunden y complican las métricas; sobrescribir en silencio permite choques; contar filas ignora los obstáculos (en E, la fila del muro tiene una sola celda).
- **Afecta a:** Emilio (`camino`, `rendimiento`, `duracion`, `combustible_para`, `reservar`), Oswaldo (la API que su carro ya usa), Ilan (pruebas de `test_mundo` y `test_config`), Joel (combustible y `RECARGA` en el log).

## 2026-11-24 — Buzón con retraso y cosechadora administradora: casos no especificados
- **Estado:** DECIDIDO.
- **Quién:** Joel, en nombre de Emilio (mensajes y cosechadora).
- **Decisión:**
  1. **Reintento = servicio nuevo** (`#n + 1`). Así cada servicio tiene exactamente un cfp por carro.
  2. **Espera de propuestas:** `espera_propuestas + 2 × retraso máximo`, porque se pueden retrasar la llamada y la respuesta. Se corrigió el texto de la especificación.
  3. **La llamada se evalúa justo después de cosechar**, en el mismo tick (como el `LLENA` de v0.1). Si se evaluara al inicio del paso siguiente, la subasta saldría un tick tarde frente a la base.
  4. **En `FIN` la cosechadora sigue vaciando su buzón:** un mensaje viejo sin leer deja `hay_pendientes` en verdadero y la simulación nunca termina.
  5. **Sin estados nuevos:** ir a recargar usa `REGRESANDO_A_BASE` y `EN_BASE` (el validador, el visor y Unity solo conocen los 7 estados).
  6. **Combustible de la cosechadora:**
     - tras cada transferencia estima solo la siguiente carga; con todo lo que falta del camino, un tanque chico nunca alcanzaría;
     - la espera estimada es la mayor entre la teórica y la última que vivió, y el regreso lleva un margen del 25 %;
     - **regreso de emergencia:** si mientras cosecha o espera ya solo le alcanza para volver respetando la reserva, regresa (con el grano) y vuelve a su lugar después de recargar. No lo hace si ya tiene un carro en camino (contratado, o el asignado al que avisó con `LLENA`), porque ese carro la seguiría hasta su base y se estorbarían.
  7. **Rutas en el tiempo de la cosechadora:** usa las mismas reglas del carro (`docs/equipo/oswaldo/carro.md` §12): compromiso con el plan anterior, y los agentes quietos se suponen en su celda todo el horizonte. Una espera porque la siguiente celda está ocupada es `RESTRICCION R3` (una por espera) y solo es `BLOQUEO` si dura más que el horizonte. En la línea base (1 + 1, directa) se conserva el código de v0.1.
  8. **Carro (en nombre de Oswaldo):** con el tanque lleno ya no rechaza por combustible. En un mapa donde el viaje no alcanza ni con el tanque lleno, rechazar siempre dejaba a la cosechadora llamando para siempre (pasó en F).
  9. **Escenario F:** tanques de 100 L (cosechadora) y 60 L (carro). Con 60 y 40 L, una cosechadora en la esquina lejana no completaba ni una carga más el regreso. Las 80 corridas de F (4 estrategias × 20 seeds) terminan, y cada una tiene al menos 8 restricciones `combustible_reserva` y al menos 115 eventos `RECARGA`.
- **Alternativa considerada:** reintentar con el mismo id; estimar todo el camino; un estado `RECARGANDO`; dejar que el carro rechace siempre que no alcance.
- **Por qué se descartó:** rompe «un cfp por servicio»; con tanques chicos la cosechadora nunca saldría; los consumidores del log lo rechazarían; ciclo infinito de subastas.
- **Limitación conocida:** en F todavía hay unos pocos ticks con un tanque en 0 L (9 en unos 40,000 ticks, al esperar mucho a un carro ya en camino). R11 se cumple (nunca negativo) y queda un aviso en el log de consola.
- **Afecta a:** Oswaldo (regla 8), Ilan (pruebas de integración de D, E y F), Joel (experimentos).

## 2026-11-25 — Terreno realista: la forma del campo entra por Python (trace 2.3)
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos), con base en el KML y las convenciones de Oswaldo (`harvest-simu-visualization/docs/cultivo/`).
- **Decisión:**
  1. El KML de El Pueblito se convierte **en Python** en un mapa de celdas (`config/mapas/el_pueblito.json`). La simulación corre sobre ese mapa y Unity lo recibe en el **trace 2.3** (`tamano_celda_m`, `caminos`, `fuera_de_campo`, `lotes`, `altura_m` y `geo`).
  2. Unity dibuja con `geo.formas` (y reutiliza el código de mallas de `CultivoDesdeKML.cs`), pero no calcula pasadas.
  3. La cuadrícula se gira con el rumbo común de los surcos, así que una fila es una pasada. Las celdas son de 12 m, como en la vista realista.
  4. Los caminos trazados en segmentos se **sueldan** con una tolerancia de 5 m, y cada unión queda en un reporte. Lo que siga suelto es un error del KML.
  5. Reglas nuevas: **R12** (nadie sale del predio) y **R13** (los carros no pisan el cultivo en pie). R13 solo aplica con mapa y `politica.respetar_cultivo`.
  6. La bodega y las bases van en un **patio** junto al camino, no sobre él.
  7. Con mapa, el campo se reparte por lotes completos entre las cosechadoras, y cada lote empieza por la orilla que toca un camino.
  8. El trace es 2.3 solo si hay mapa: A–F siguen siendo 2.2 y dan las mismas métricas.
- **Alternativa considerada:** que Unity calcule las pasadas con `PasadasCultivo.cs`; un rectángulo con el área del predio; caminos rasterizados por área; la bodega sobre el camino.
- **Por qué se descartó:** habría dos fuentes de verdad; se perdería la forma, que es justo lo que se quiere estudiar; un camino de 4 m nunca ocupa la mitad de una celda de 12 m y la red quedaría partida; una máquina estacionada sobre un camino de una celda lo tapa para siempre.
- **Afecta a:** todos. Detalle en `docs/especificacion_terreno.md`.

## 2026-11-26 — M1: despacho aprendido y carro que no encierra a la cosechadora en traslado
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos). La regla 2 toca el carro y la cosechadora (Oswaldo y Emilio): se avisa en el PR.
- **Decisión:**
  1. **M1 entra como `politica.aviso`** (`umbral` por defecto, `qlearning` o `sarsa`). Solo funciona con subasta, porque usa `SOLICITUD_SERVICIO`.
     - La tabla Q se entrena aparte (`tools/entrenar_despacho.py`, seeds 1000 y siguientes) y se versiona en `config/aprendizaje/`.
     - La simulación solo la lee: sin exploración y con el umbral como respaldo en los estados que no conoce.
     - Las estrategias `qlearning` y `sarsa` son `anticipada` con el aviso aprendido. Van en `ESTRATEGIAS_APRENDIDAS`, no en `ESTRATEGIAS`, porque necesitan tabla por escenario.
  2. **El carro no se estaciona en el paso de una cosechadora que se traslada** (`mundo.paso_de`: su destino y los dos siguientes pasos de la ruta que respeta R13).
     - Si no hay otra vecina libre, el carro se hace a un lado o espera donde está.
     - Explorando en G, un carro llegaba temprano mientras la cosechadora rodeaba la arboleda y se quedaba en la única salida sin cultivo. Ella no se llenaba y él solo se mueve después de la transferencia, así que la corrida llegaba a `max_ticks`.
     - Con las estrategias fijas no se había visto, pero el mismo atasco podía pasar con cualquier aviso temprano.
     - A–G dan exactamente las mismas métricas que antes (D, E, F y G comprobados).
  3. **`comparar_contra_base` acepta otra referencia** (`"referencia"` en el JSON del experimento). M1 se compara contra `anticipada`, que es la misma política salvo el aviso.
- **Alternativa considerada:** una tabla única para todos los escenarios; aprender durante las corridas de evaluación; que la cosechadora cruce el cultivo cuando el carro le estorba.
- **Por qué se descartó:**
  - La tabla única mezcla campos donde el aviso importa de forma muy distinta: en D casi nada, en G mucho.
  - Aprender durante la evaluación rompe la reproducibilidad: la seed dejaría de determinar el trace.
  - Cruzar el cultivo rompe el espíritu de R13 por una falla de coordinación.
- **Afecta a:** Oswaldo (`carro._acompanar`), Emilio (`cosechadora.celdas_de_paso`), Ilan (prueba de regresión en `test_terreno_integracion.py`). Detalle en `docs/especificacion_mejoras.md` §M1.

## 2026-11-26 — M1 en Unity: cada decisión del despacho aprendido queda en el log
- **Estado:** DECIDIDO.
- **Quién:** Joel (Datos), con la vista de Unity (Mario Giovanni).
- **Decisión:**
  1. Evento nuevo `DECISION_DESPACHO` (estado, valores Q, acción y origen), solo con `politica.aviso` aprendido.
  2. `config.aprendizaje` guarda qué tabla decidió (ruta y sha256).
  3. Métricas `decisiones_despacho`, `pedidos_tabla`, `pedidos_respaldo` y `cliffs_despacho`.
  4. El servidor lista por escenario las estrategias que puede correr.
  5. Unity muestra la decisión en la placa y en la tarjeta del agente.
- **Alternativa considerada:** meter la decisión en el payload del `SOLICITUD_SERVICIO`; que Unity cargara la tabla y recalculara la decisión.
- **Por qué se descartó:**
  - El payload solo existe cuando se pide, y la mitad de lo que aprende el agente son las veces que decide seguir, además del cliff.
  - Recalcular en Unity rompe la regla de que Unity solo lee el trace (habría dos fuentes de verdad).
- **Afecta a:** Mario Giovanni (Unity: el cargador acepta el evento nuevo; un Unity anterior rechaza los traces de `qlearning` y `sarsa`) e Ilan (pruebas). Detalle en `docs/especificacion_mejoras.md` §M1.

## 2026-11-26 — Hileras: cabeceras, pasadas paralelas a las hileras y vueltas Dubins
- **Estado:** DECIDIDO (fases H0–H3 del plan de hileras y rutas).
- **Decisión:**
  1. **`politica.movimiento`:** `celdas` (por defecto, el de siempre) o `hileras` (requiere mapa). Parámetros nuevos en `config.maquinas`: radio de giro de 7.5 m, 6 km/h cosechando y 5 km/h en la vuelta.
  2. **Cobertura como Fields2Cover** (`mapa/cobertura.py`):
     - cabecera de `k = ceil(2R / s)` celdas en los extremos de las hileras y una celda en las orillas;
     - pasadas = tramos de fila del interior;
     - descomposición boustrophedon en bloques;
     - orden snake o boustrophedon, el de menor costo de vueltas.
     - No se usa la librería: en PyPI solo hay código fuente que exige compilar C++ con GDAL y OR-tools. Se implementan sus pasos sobre la cuadrícula.
  3. **Cabecera primero («abrir el campo»).** Una secuencia que nunca obliga a cruzar cultivo: solo se cosecha cabecera alcanzable por rastrojo o camino. Cada pasada se entra de frente desde una celda de cabecera ya cosechada; la cabecera alrededor de un obstáculo en medio del lote se cosecha cuando las pasadas llegan a ella.
  4. **R14 (`R14_hileras`):** a una pasada se entra de frente, nunca de lado.
  5. **Vueltas:** el cambio de pasada dura lo que la curva de Dubins (`mapa/dubins.py`, Shkel y Lumelsky): 4 ticks para una Ω de 12 m o una U de 24 m.
  6. **Carro con hileras:** no persigue a la cosechadora mientras se traslada. Libra su paso, avanzando por el pasillo si no hay lado libre, y espera. Sin la bandera el carro sigue igual.
- **Resultado en G** (`anticipada_plus`, seed 0):

| | Celdas | Hileras |
|---|---|---|
| Ticks | 1463 | 1803 |
| Ocio | 360 | 397 |
| Entradas de lado fuera de la cabecera | 102 | 0 |
| Pasos sobre cultivo | 23 | 0 |

  Las 4 estrategias terminan sin colisiones. El tiempo sube porque las vueltas y la cabecera ahora cuestan lo que cuestan.
- **Alternativa considerada:** compilar Fields2Cover y llamarlo desde Python; mantener el BFS y solo prohibir entrar de lado; cosechar la cabecera al final.
- **Por qué se descartó:**
  - Compilar Fields2Cover es una dependencia pesada para la simulación y el CI.
  - Prohibir solo la entrada de lado deja atascos y vueltas de radio 0.
  - Dejar la cabecera al final obliga a dar las vueltas sobre cultivo en pie.
- **H4, A\* con rumbo** (`rutas.astar_rumbo_tiempo`): con hileras, los traslados de la cosechadora y del carro dejan el BFS y usan A* sobre (celda, rumbo, tick), con las mismas reservas y el mismo horizonte.
  - Girar 90° cuesta el cuarto de circunferencia a su velocidad. La media vuelta es una vuelta en K de varios ticks: 4 la cosechadora; el carro (R = 6 m, 10 km/h), 0 y 2.
  - En G con `anticipada_plus` pasa de 29 vueltas de 180° en un tick a 0, y termina en 1999 ticks con 454 de ocio.
  - La métrica cuenta como instantánea solo la inversión sin al menos 2 ticks detenida.
- **H7 y H8, con dos arreglos:**
  - **Escenario nuevo `escenario_g_hileras`:** es G con `movimiento = "hileras"`, para el servidor y Unity.
  - **Atasco 1, el carro que espera:** al combinar hileras con despacho anticipado aparecieron atascos. El carro que espera a la cosechadora en traslado ahora se aparta de **toda** su ruta, no solo de los dos pasos siguientes, y suelta su plan viejo para no dejar reservas fantasma.
  - **Atasco 2, el giro en el sitio:** ahora acumula su avance (`rutas.progreso_de_giro`). Antes, al replanear cada tick, la máquina empezaba el giro desde cero y nunca salía.
  - **Sin la bandera nada cambia.** Resultados en `docs/resultados_hileras.md`.
- **H6, descarga en marcha** (`politica.descarga_en_marcha`, requiere hileras; solo actúa con subasta):
  - el carro hace una cita en el lateral de rastrojo de la pasada actual o de la siguiente;
  - con la cosechadora a su altura pasa a `RECIBIENDO_EN_MARCHA` y avanzan en paralelo mientras ella le pasa grano;
  - al vaciarse ella, o llenarse el carro, se envía `TRANSFERENCIA_TERMINADA` como siempre.
  - **Alternativa descartada:** carro detrás de la cosechadora en la misma fila. Así no está a su lado para recibir, y el sinfín de una cosechadora real descarga hacia un costado.


## 2026-11-30 — Regresión del campo real (G): línea base que se regenera a propósito
- **Estado:** DECIDIDO (K1 del cierre antes de M2, `docs/plan_terreno.md`).
- **Decisión:**
  1. `tests/test_regresion_g.py` congela `escenario_g`, `escenario_g_hileras` y `escenario_g_en_marcha` con `anticipada_plus` (seed de la config).
  2. Por corrida se guardan las métricas escalares y una **huella**: el SHA-256 de los checksums de todos los ticks, en orden. Así se detecta un cambio de trayectoria aunque los totales no cambien.
  3. El fixture `tests/fixtures/regresion_g.json` lo escribe `tools/generar_regresion_g.py`. Si un PR cambia G a propósito, se regenera con esa herramienta, el PR explica por qué y se regeneran los traces de G de Unity.
- **Alternativa considerada:**
  - agregar G a `tests/test_regresion.py`;
  - congelar solo los totales (ticks y ocio);
  - reutilizar la corrida de `test_terreno_integracion.py`.
- **Por qué se descartó:**
  - **La regresión de v0.1 es otra cosa:** congela el código de una etiqueta y no se regenera nunca; mezclarlas confundiría cuál se puede regenerar.
  - **Los totales no bastan:** el trace de G que tenía Unity (25 nov) daba los mismos 1463 ticks y el mismo ocio, pero su ruta cambiaba desde el tick 641 sin que ninguna prueba lo detectara.
  - **No hace falta reutilizar corridas:** las tres cuestan ~35 s en total (medido), poco frente a los ~4 min del CI.
- **Verificado:** la huella es la misma en procesos distintos y con otro `PYTHONHASHSEED`.

## 2026-11-30 — G con incertidumbre: la cosechadora llena sin acceso para carros se traslada a un punto de espera
- **Estado:** DECIDIDO (K3 del cierre antes de M2).
- **Decisión:**
  1. **Escenario nuevo** `config/escenario_g_incertidumbre.json`: G con la incertidumbre moderada de D (rendimiento 1–2, duración extra hasta 1 tick, 10 % de mensajes con 1 tick de retraso). Experimento: `config/experimentos/terreno_g_incertidumbre.json`.
  2. **Corrección de un atasco que solo aparece con rendimiento variable:**
     - Si una cosechadora se llena en una celda sin ninguna vecina alcanzable por los carros desde la bodega (`mundo.bloqueadas_para(carro)`, es decir, fijas + cultivo en pie), se traslada llena a la celda más cercana por donde ella puede andar que sí tenga esa vecina.
     - Usa `_retorno`, el mismo mecanismo de la vuelta por combustible, y pide carro al llegar (en `directa` envía ahí el `LLENA`).
     - Se registra como `RESTRICCION R13_cultivo_en_pie` («llena en … sin acceso para carros: espera en …»).
     - No hay estados nuevos: el traslado es `YENDO_A_CAMPO`, como la vuelta por combustible.
- **Caso:**
  - Con la seed 5, `cosechadora_1` termina un tramo de fila cortado por un obstáculo y lo rodea cruzando su cultivo en pie (su regla de traslado). Luego se llena en [44, 37]: obstáculos al este y al sur, cultivo al oeste y al norte.
  - El carro guardaba el `LLENA` y lo reintentaba cada tick. La otra cosechadora ya había terminado, así que nada liberaba camino y la corrida llegaba a `max_ticks`, con las 4 estrategias.
  - Sin incertidumbre se quedaba en 119/120 y nunca pasaba.
- **Alternativas consideradas:**
  - dejar que el carro cruce cultivo en pie como último recurso;
  - que la cosechadora no coseche una celda que la llenaría sin acceso;
  - un estado nuevo `REUBICANDOSE`.
- **Por qué se descartaron:**
  - R13 es estricta para los carros (decisión del terreno).
  - La cosechadora no conoce el rendimiento de la celda antes de cosecharla.
  - Un estado nuevo rompe el vocabulario del trace y de Unity.
- **Efecto en lo anterior:** ninguno. La regresión de G (K1) y la de v0.1 no cambian: sin incertidumbre nunca se llena sin acceso.
- **Fuera de alcance:** M1 con incertidumbre en G. Las tablas se buscan por el nombre del escenario, y `politica.qtabla` es una sola ruta para los dos algoritmos; haría falta algo como `qtabla_escenario`.

## 2026-11-30 — G realista y recomendación de flota por ganancia neta
- **Estado:** DECIDIDO (Joel). Plan: `docs/planes/plan_g_realista.md`.
- **Decisión:**
  1. **Escenario nuevo `escenario_g_real`** con atributos reales de las máquinas. A–F y las variantes de G no cambian.
     - **Máquinas:** John Deere S7 700, y Kinze 1121 con John Deere 8R 410. Cada dato lleva su fuente o su supuesto.
     - **Tick de 1.44 s,** con un número entero de ticks por celda según la máquina y su estado: carro vacío 2 (15 km/h), carro cargado 3 (10 km/h), cosechadora cosechando 5 (6 km/h).
     - **Movimiento por hileras,** con la descarga en marcha como bandera que se compara.
  2. **Flota de 2 cosechadoras + 2 carros por ahora.** Recomendar la cantidad según la ganancia neta es parte de la idea central del simulador, así que queda como **prioridad (RF)**, justo después de G realista.
  3. **Camión y centro de acopio:** fuera del proyecto. La bodega del predio es el punto de entrega.
- **Alternativa considerada:**
  - varias celdas por tick para las máquinas rápidas;
  - una cosechadora mediana;
  - modelar el camión y el acopio.
- **Por qué se descartó:**
  - Varias celdas por tick rompen «un paso por tick», la detección de intercambios y las reservas.
  - La S7 700 ya tiene fuentes citadas (la mediana queda como variante de sensibilidad).
  - El camión y el acopio no hacen falta para lo que el proyecto quiere responder.

## 2026-11-30 — G realista R0–R1: fichas con origen, sección `real` y ticks por celda
- **Estado:** DECIDIDO (plan `docs/planes/plan_g_realista.md`).
- **Decisión:**
  1. **Fichas** en `config/maquinas/` (S7 700, Kinze 1121 con 8R 410 y el maíz de El Pueblito) y fuentes en `config/fuentes.json`.
     - Cada dato lleva exactamente uno de `fuente` o `supuesto`.
     - `fichas.cargar_ficha` rechaza un dato sin origen, una fuente que no existe, un campo desconocido o una unidad de otra dimensión.
     - Las conversiones están en `unidades.py`, sin dependencias.
  2. **Fuentes no verificables hoy.** Solo el DLG del 8R 410 se pudo reabrir (potencia, tanque, radio de giro y consumos medidos). Deere, Kinze y el USDA responden 403 o se arman con JavaScript. Esas fuentes quedan con `verificada: false` y una nota, en lugar de presentarlas como comprobadas. El rendimiento de 4.5 t/ha queda como supuesto porque el dato municipal del SIAP no se pudo descargar.
  3. **Sección `real` del escenario.** Con ella, las capacidades, las tasas, el grano por celda, `max_ticks` y `maquinas` salen de las fichas, y repetirlos en el escenario es un error (una sola fuente). Sin `real` todo sigue igual: un tick por celda para todos, y el trace no lleva la clave.
  4. **`ticks_por_celda`:** el k ≥ 1 cuya velocidad resultante se acerca más a la real; en empate, el más lento.
     - Ejemplo: 12 km/h cae en 2.5 ticks y queda en 3 (10 km/h, error de 2 km/h), no en 2 (15 km/h, error de 3).
     - Un `round` simple daba 2 por el redondeo al par.
  5. **Con `real` no se exige que la tolva sea múltiplo del grano de una celda:** 7 641 kg no es múltiplo de 65 kg. Una tolva real no se llena exacta, y la cosechadora ya se considera llena cuando la siguiente celda no cabe, como con rendimiento variable.
- **Alternativa considerada:** usar `pint` para las unidades; presentar todas las fuentes como verificadas; permitir los valores en el escenario y en las fichas a la vez.
- **Por qué se descartó:** son unas 15 unidades, y no justifican una dependencia nueva; las fuentes sin verificar no pueden presentarse como comprobadas; dos fuentes para el mismo dato se contradicen con el tiempo.

## 2026-11-30 — G realista R2: avanzar k ticks por celda
- **Estado:** DECIDIDO.
- **Decisión:**
  1. **`real` exige `movimiento = hileras`.** El avance de k ticks por celda se implementó solo en el A* con rumbo (`rutas.astar_rumbo_tiempo`), que ya trabajaba con acciones de duración variable:
     - seguir derecho dura k ticks;
     - girar 90° dura `giro90` + k;
     - el primer avance descuenta `ya_esperado`, los ticks que la máquina ya lleva en su celda.

     La heurística pasa a k·d − (k − 1), que sigue siendo admisible. El BFS en el tiempo no cambia. Con k = 1 el A* es idéntico al de siempre, y la regresión de A–F y de G no cambia.
  2. **Horizonte por mundo.** `mundo.horizonte` vale `rutas.HORIZONTE` (10) o, con `real`, `horizonte_s / segundos_por_tick` (50). Reemplaza las 14 apariciones de `rutas.HORIZONTE` en los agentes.
  3. **Giros y vueltas de cabecera en segundos** con `real`: el cuarto de vuelta de la cosechadora (π · 7.5 m / 2 a 5 km/h) son 6 ticks, de los que 3 son el avance. Sin `real`, el cálculo de siempre.
  4. **Movimientos que no pasan por el planificador.** Cosechar, entrar a una pasada y que el carro se haga a un lado también esperan su k. `simulacion` guarda en cada agente `_llegada_tick`, el tick en que llegó a su celda.
  5. **R15 (nadie cambia de celda antes de su velocidad máxima) va en `tools/verificar_terreno.py`, no en el validador de formato.** El validador no revisa reglas físicas, como un paso por tick o los intercambios: esas las revisan el verificador y las pruebas de integración, y R15 sigue esa división.
  6. **Clasificar el desvío del carro, con `real`, usa el horizonte clásico (10 ticks, unos 15 s), no el de 50.** Solo decide con qué etiqueta se registra una `RESTRICCION`. El perfil mostró que con 50 ticks era el 68 % del tiempo de la corrida: pasa de 118 s a 46 s con el mismo resultado. Sin `real` no cambia nada (el horizonte ya es 10).
- **Medido:** G real con las 4 estrategias termina con R15 = 0, sin colisiones, bloqueos ni violaciones de R12 o R13, y entrega el 100 %. La primera corrida tenía 2 entradas a pasada en 1 tick, que corrigió la compuerta del punto 4. Cada corrida tarda unos 100–120 s.
- **Alternativa considerada:** agregar al estado del BFS los ticks que lleva en la celda; contar los ticks de espera en el agente sin tocar el planificador.
- **Por qué se descartó:**
  - El estado del BFS crecería ×k con un horizonte 5 veces más largo.
  - Si se espera en el agente sin avisar al planificador, las reservas dirían que llega antes de lo que llega, y los demás planearían alrededor de algo falso.

## 2026-11-30 — G realista R3–R4: mapa de rendimiento en kg y combustible por tiempo
- **Estado:** DECIDIDO.
- **Decisión:**
  1. **R3, rendimiento.** El grano está en kg (1 unidad = 1 kg). Con `real`, el rendimiento de cada celda sale de un campo espacial con semilla:
     - ruido gaussiano por celda, del generador «rendimiento»;
     - 3 pasadas de un promedio de caja de radio 3 celdas (36 m, supuesto de la ficha del cultivo);
     - normalizado y llevado a 4.5 t/ha con CV de 10 %.

     Resultado: 114.8 t, CV de 0.10 y manchas (las celdas vecinas se parecen más que las lejanas). Las seeds varían. Va en Python puro, sin numpy (no está en `requirements.txt`).
  2. **R4, combustible por tiempo según el estado** (L/h × segundos por tick):
     - **Carro:** las mediciones del DLG del 8R 410, verificadas: cargado 76.3 L/h (transporte pesado), vacío 23.4 L/h (ligero).
     - **Cosechadora:** potencia × carga del motor × consumo específico, que es un **supuesto** de 240 g/kWh. Da 64.6 L/h cosechando y 34.5 L/h en traslado o transfiriendo (el sinfín).
     - **Ralentí:** 8 L/h, supuesto.
     - **Tanques:** salen de las fichas (950 y 651 L).

     G real con `anticipada_plus` gasta 384 L, unos 15 L/ha, dentro del orden de magnitud de la cosecha de maíz.
- **Cambio respecto al plan (D4):** no se usa la ecuación de ASABE D497. No se pudo verificar la norma ni su forma exacta, y citarla sin comprobarla sería presentar un dato como verificado. Se usa lo medido (DLG) y un supuesto explícito para la cosechadora, que entra al análisis de sensibilidad.
- **Alternativa considerada:** la ecuación de ASABE D497 tal como la usó el proyecto personal; numpy o gstools para el campo de rendimiento.
- **Por qué se descartó:** la ecuación no se pudo verificar; numpy y gstools serían una dependencia directa nueva solo para 1772 celdas.

## 2026-11-30 — G realista R5: trace 2.5, métricas en unidades reales y sensibilidad
- **Estado:** DECIDIDO.
- **Decisión:**
  1. **Trace 2.5** (solo agrega campos a la 2.4): `mundo.segundos_por_tick` y `mundo.unidad_grano = "kg"`. `config.real` lleva las fichas resueltas con el origen de cada dato y las fuentes citadas. El validador exige los dos campos en 2.5, y el visor y el dashboard la aceptan.
  2. **Métricas en unidades reales** (solo con 2.5; las corridas de siempre no cambian):
     - `tiempo_completacion_h` y `tiempo_ocioso_total_h`;
     - `toneladas_entregadas` y `hectareas`;
     - `ha_por_hora` y `ha_por_hora_por_cosechadora`;
     - `litros_por_ha` y `litros_por_tonelada`.

     `eficiencia_campo` se multiplica por k de cosecha: con ticks de 1.44 s, una celda cuesta 5 ticks y el máximo ya no es una celda por tick (daba 12 %; es 66 %).
  3. **`real.factores = {rol: {campo: multiplicador}}`** para el análisis de sensibilidad; el origen del dato queda anotado con el factor. Con ticks de 1.44 s las velocidades solo pueden ser 30/k km/h, así que la sensibilidad de la velocidad del carro compara 15/10 contra 10/7.5 km/h, no ±20 % (que redondea a lo mismo).
  4. **Experimentos:**
     - `g_real_estrategias` (4 estrategias × descarga en marcha × 20 seeds);
     - `g_real_sens_rendimiento` (3, 4.5 y 6 t/ha);
     - `g_real_sens_carro`.
- **Hallazgo para RF:** con 3 cosechadoras G real tarda lo mismo que con 2 (2.80 h). Las zonas se reparten por lote completo y el lote C (919 celdas) sigue siendo de una sola cosechadora; el lote grande solo se parte si hay más cosechadoras que lotes. RF necesita un reparto balanceado (partir los lotes en bandas según el número de cosechadoras); si no, recomendaría flotas por un artefacto del reparto, no por la economía.
- **Alternativa considerada:** escribir 2.4 con los campos nuevos; métricas en unidades reales para todos los traces.
- **Por qué se descartó:** un consumidor 2.4 no sabría que el tick ya no vale ~7.2 s; las métricas de A–G no deben cambiar.

## 2026-11-30 — G realista R7: la cita de la descarga en marcha no puede estar en el paso del traslado
- **Estado:** DECIDIDO.
- **Decisión:** con `real`, la celda de cita del carro para la descarga en marcha excluye las celdas que la cosechadora necesita para su traslado (`mundo.paso_de`).
- **Caso:** en G realista con descarga en marcha, las seeds 7–9 de `anticipada` y `anticipada_plus` llegaban a las 8 h (89 % entregado).
  - La cita del carro quedaba en el camino de la cosechadora, que se trasladaba a su siguiente pasada sin estar llena.
  - Ella esperaba a que el carro se quitara, y él, en `ESPERANDO_TRANSFERENCIA`, esperaba a que ella se llenara.
  - Con k ticks por celda ella llega más tarde de lo que estima la cita, y por eso apareció aquí.
- **Sin `real` no cambia** (regresión de G en marcha). El defecto ahí es latente: no apareció en sus 80 corridas verificadas.
- **Resultado:** 80/80 corridas sin fallas con descarga en marcha.
- **Hallazgo:** con máquinas reales, la descarga en marcha termina 2.4 % antes, pero con +85 % de ocio y +17 % de diésel (el carro avanza cargado junto a la cosechadora). No es una mejora clara como en G con hileras. Detalle en `docs/resultados_g_real.md`.
- **Alternativa considerada:** aplicar la corrección también sin `real`; quitar la descarga en marcha de G realista.
- **Por qué se descartó:** aplicarla sin `real` cambiaría los resultados publicados de G en marcha sin que haya un caso que falle; quitar la descarga en marcha impediría medirla con máquinas reales.

## 2026-11-30 — Costos y flota F1: campo rectangular generado y reparto balanceado
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`).
- **Decisión:**
  1. **Sección `campo = {"largo_m", "ancho_m"}`** en la configuración, en lugar de `mapa`. `mapa/rectangulo.mapa_rectangular` arma en memoria un mapa con el formato de `config/mapas/*.json`:
     - fila 0 de servicio, con la bodega y 8 bases transitables;
     - un camino perimetral;
     - un solo lote «A» con las hileras a lo largo del lado largo;
     - `geo` sin georreferencia (`epsg = 0`).

     El mapa queda con `archivo = "generado:campo_LxA"` y su sha256. El lado más corto debe medir al menos 60 m (5 pasadas), porque con menos no cabe la vuelta de cabecera.
  2. **Reparto balanceado entre cosechadoras, solo con `real`.** Se empieza con los lotes enteros; mientras falten unidades o una cosechadora lleve más de 1.15 × la carga media, se parte en una banda de filas más el lote cuyas bandas son más grandes. Las bandas tienen el mismo número de celdas (±1 fila).
     - Rectángulo de 100 ha con 3 cosechadoras: 2324, 2324 y 2241 celdas (antes, mitades sucesivas: 50/25/25).
     - El Pueblito con 3: 593, 574 y 605 (antes, lote C entero, 919). G real con 3+3 baja de 2.80 h a 2.04 h.
     - Con 2 no cambia (919 y 853), así que la regresión de G real y la de G no cambian.
  3. **`tools/verificar_terreno.py --campo LARGOxANCHO`** verifica campos generados.
- **Alternativa considerada:** dibujar polígonos arbitrarios; partir siempre en bandas iguales (también sin `real`).
- **Por qué se descartó:** Joel pidió un campo rectangular; partir siempre cambiaría los resultados publicados de G.
- **Observación:** en un campo de 6 ha, 2 de 10 corridas con despacho anticipado registran un `BLOQUEO` (espera larga). No es una colisión ni una violación de regla.

## 2026-12-01 — Costos y flota F2: tiempo de cálculo, rutas más rápidas y atascos de carros en campos grandes
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F2).
- **Medición antes (30 nov, `anticipada_plus`, seed 0, campo cuadrado):** 10 ha en 3–6 s; 50 ha en 146–155 s; 100 ha con 1+1 en 567 s. 100 ha con 2+2 y 200 ha no terminaban.
- **Hallazgo 1, el tiempo:** con el perfilador, 50 ha tardaba 272 s. El A* con rumbo era ~37 %, los BFS ~40 % (la mitad solo en `rutas.vecinos`) y `clasificar_desvio`, que solo etiqueta los desvíos (RESTRICCION), ~26 %.
- **Optimización sin cambiar resultados** (la huella de G, G hileras, G en marcha, G real y los campos de 10 ha es idéntica):
  1. `rutas.bfs`, `rutas.distancias` y `rutas._bfs_tiempo` calculan los vecinos en línea, en el mismo orden N, E, S, O.
  2. `rutas.astar_rumbo_tiempo` indexa las reservas por celda (casi ninguna celda tiene), calcula en línea la heurística y la clave, y salta las entradas obsoletas de la cola (solo existen después del horizonte y no agregaban nada).
  3. `rutas.clasificar_desvio` sale antes cuando la ruta ya mide la distancia Manhattan, o cuando la ruta en el tiempo mide lo mismo que la espacial (ninguna regla la alargó). El R13 del carro hace el segundo BFS solo si la ruta es más larga que la Manhattan.
  4. `Mundo.distancia_fija`: la cosechadora mide en cada tick su distancia a la base (regla de la reserva de diésel) con un mapa de distancias guardado, porque los bloqueos fijos no cambian.
- **Hallazgo 2, los atascos** (solo con `real`; sin `real` no cambia nada):
  1. **Carro trabado en la bodega** (100 ha 2+2): con k ticks por celda, un carro no puede salir de su celda en un tick. El que actúa antes lo veía ocupado solo en este tick, planeaba entrar a su celda en el siguiente y la reservaba; entonces el trabado tampoco podía quedarse para salir. Corrección: un carro en viaje sin reservas después del tick actual cuenta como quieto (`Carro._trabado`).
  2. **Desalojo que no quedaba** (200 ha 2+2): `Mundo.reservar` respeta la reserva de quien reservó primero, así que el desalojo de `_pedir_paso` no quedaba si el reclamado ya tenía su celda reservada (la documentación decía lo contrario). Ahora, si el reclamado está pegado, el desalojo sí la reemplaza (`Mundo.reservar(forzar=...)`).
  3. **De frente en un pasillo de una celda** (200 ha 2+2: rastrojo entre cultivo en pie, o el camino perimetral): el desalojo de una celda a la vez no alcanza, porque el reclamado retrocede y al tick siguiente vuelve a entrar. Ahora cede uno y espera en un **refugio**, la celda más cercana fuera de la ruta del otro, hasta que se cruzan (`Carro._ceder_de_frente`, `_refugio_vigente`, con tope de 1 000 ticks). Cede el que va a la celda donde está el otro (100 ha 4+3: dos cargados le tapaban la salida de la bodega al vacío que estaba adentro); si no, el vacío; si los dos van igual, el de id mayor.
- **Medición después** (en paralelo con 8–18 corridas a la vez, así que cada una tarda más que sola): 10 ha en 1–3 s; 50 ha en 52–74 s; 100 ha con 2+2 en 200 s sola (260–330 s en paralelo); 100 ha con 1+1 en 216 s; 150 ha en 627–677 s; 200 ha en 1 011–1 141 s.
- **Verificación:** 18 corridas de 10 a 200 ha, flotas de 1+2 a 4+4, 5 seeds en 100 ha y las estrategias `anticipada_plus`, `anticipada` y `base`. Todas entregan el 100 %. G real entró a la regresión congelada (`tests/test_regresion_g.py`), y las reglas nuevas tienen pruebas en `tests/test_campo_grande.py`.
- **Decisión de F2** (la regla escrita en el plan): 100 ha con 2+2 tarda entre 2 y 6 min, así que la recomendación usa **s = 3 seeds y hasta 4 candidatas**. Con 12 corridas en paralelo, 100 ha tarda ~5 min de reloj y 200 ha ~20 min.
- **Siguiente, si hace falta más velocidad** (perfil de 100 ha 2+2, 484 s con el perfilador): A* con rumbo 51 %, BFS espaciales 23 %, `clasificar_desvio` 20 % (casi todo su ruta en el tiempo). Opciones: no repetir el BFS espacial que `_avanzar_reservando` y `clasificar_desvio` calculan los dos; una heurística de distancia real en el A* (cambia los desempates, así que exige regenerar la regresión de G); M12 (Rust).
- **Alternativa considerada:** adelantar M12 (Rust) sin perfilar; ensanchar a dos carriles el camino del campo generado.
- **Por qué se descartó:** el perfil mostró que en Python había más de la mitad del tiempo por ganar sin cambiar resultados; un camino más ancho no resolvía los pasillos de rastrojo dentro del lote ni la bodega con una sola entrada.

## 2026-12-01 — Costos y flota F3: ficha de precios con fuentes
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F3).
- **Decisión:** `config/precios/mexico_2026.json`, una ficha de tipo `precios` con el mismo formato de origen que las fichas de máquinas: cada dato lleva `fuente` (en `config/fuentes.json`, abierta y leída el 2026-12-01) o `supuesto` (con su porqué). `fichas.cargar_precios` la devuelve en las unidades del dueño (MXN/día, MXN/L, MXN/t, MXN/ha, h, ha). `unidades` suma el peso mexicano (MXN) como quinta dimensión, más `día` y `%`.
- **Valores y origen:**

  | Dato | Valor | Origen |
  |---|---|---|
  | Límite del campo | 200 ha | Ley Agraria art. 117 (DOF 14-11-2025): 100 ha de riego, y 1 de riego = 2 de temporal |
  | Diésel | 26.97 MXN/L | Profeco, promedio nacional al 13 nov 2026 |
  | Maíz al productor | 5 242.85 MXN/t | Jalisco, facturas del 28 oct 2026. El apoyo de 950 MXN/t (PV 2026) no se suma |
  | Costo de producción | 55 000 MXN/ha | Jalisco: de 50 000 a 60 000 MXN/ha (nov 2026) |
  | Tarifa de cosecha | 4 175 MXN/ha | FIRA Agrocostos, Sinaloa O-I 2026/27 (nov 2026); es la cifra FIRA más reciente encontrada |
  | Carro / cosechadora | 0.20 | Encuesta de tarifas de Iowa 2026: carro de grano 9.25 USD/acre, cosechar maíz 46.05 |
  | Renta de cosechadora | 188 000 MXN/día | Supuesto: 4 175 MXN/ha × 4.5 ha/h (G real) × 10 h |
  | Renta de carro | 37 800 MXN/día | Supuesto: 0.20 × la cosechadora |
  | Pérdida por día de retraso | 0.2 %/día | Supuesto: ~13 % entre octubre y diciembre en Ohio State (8 experimentos) |
  | Jornada | 10 h/día | Supuesto |
  | Campo por defecto | 100 ha | Supuesto (el ejemplo del plan); el Censo Agropecuario no se consultó |

- **Por qué una renta por día y no por hectárea:** en México la maquila se cobra por hectárea, y con ese cobro el costo de cosechar no depende de la flota: más máquinas siempre ganarían, porque terminan antes y pierden menos grano. Por eso la renta por día se deriva de la tarifa por hectárea a la capacidad de una jornada. El supuesto es el de quien renta las máquinas: le pagan por tenerlas ocupadas, trabajen o esperen. Es el dato más incierto y entra a la sensibilidad. F4 puede ofrecer los dos modos de cobro.
- **Hallazgo para F4:** con el rendimiento de El Pueblito (4.5 t/ha, supuesto de la ficha del cultivo), una hectárea rinde ~23 600 MXN y cuesta ~55 000 MXN producirla. La utilidad del ciclo sale negativa, como reporta la fuente («producir una hectárea cuesta hasta 60 mil pesos y no hay precio seguro»). La recomendación de flota compara la ganancia de la cosecha (ingreso − costos de cosechar), que no depende del costo de producción. La misma fuente da de 7 a 13 t/ha para Jalisco, y conviene revisar el rendimiento de la ficha del cultivo.
- **Alternativa considerada:** usar tarifas de EE. UU. convertidas a pesos; la tarifa FIRA de Jalisco PV 2024 (3 075 MXN/ha).
- **Por qué se descartó:** las tarifas de EE. UU. no reflejan el mercado mexicano (solo se usa su proporción carro/cosechadora); el documento de Jalisco 2024 no se pudo abrir y es dos años más viejo.

## 2026-12-01 — Costos y flota F4: costos, ingreso y ganancia desde el trace
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F4).
- **Decisión:** `datos/finanzas.py` calcula las cuentas en pesos a partir del trace (G realista, con `mundo.segundos_por_tick`) y de la ficha de precios. No toca la simulación, así que cambiar un precio no exige volver a simular.
  - `toneladas_por_dia(trace, jornada_h)`: los kg de CELDA_COSECHADA agrupados por jornada.
  - `economia(trace, precios, modo)`: días, renta, diésel, grano perdido por retraso, valor y ganancia de la cosecha, utilidad del ciclo, indicadores por ha y por t, punto de equilibrio y ocio por máquina.
- **Tres modos de cobro de la renta:**
  - **«hora» (por defecto):** n · horas / jornada · renta diaria. Mientras la máquina trabaja, equivale a la maquila por hectárea (la renta diaria se derivó de ella); si la flota sobra, el tiempo ocioso también se paga.
  - **«dia»:** días completos.
  - **«ha»:** la maquila tal como se cobra en México; no depende de la flota.
  - **Por qué «hora» y no «dia»:** con días completos, un campo de 6 ha que se cosecha en 0.64 h pagaba un día entero por máquina (452 000 MXN contra 31 000 de la maquila).
- **Corrección al plan:** el plan restaba la pérdida por retraso del ingreso y además la contaba como costo, así que la restaba dos veces. Ahora el valor de la cosecha son las toneladas entregadas × precio, y la pérdida es solo un costo.
- **Valores (`anticipada_plus`, seed 0, cobro por hora):**

  | Campo | Flota | Horas | Días | Costo de cosechar | Ganancia de la cosecha | Punto de equilibrio |
  |---|---|---|---|---|---|---|
  | G real (25.5 ha) | 1+1 | 5.4 | 1 | 4 787 MXN/ha | 479 891 MXN | 11.40 t/ha |
  | G real | 2+2 | 2.8 | 1 | 4 960 MXN/ha | 475 457 MXN | 11.44 t/ha |
  | 100 ha | 1+1 | 17.8 | 2 | 4 072 MXN/ha | 1 936 511 MXN | 11.27 t/ha |
  | 100 ha | 2+2 | 9.5 | 1 | 4 324 MXN/ha | 1 911 526 MXN | 11.32 t/ha |
  | 100 ha | 3+3 | 6.5 | 1 | 4 465 MXN/ha | 1 897 490 MXN | 11.34 t/ha |

  - **Coinciden con las fuentes:** el costo de cosechar cae cerca de los 4 175 MXN/ha de FIRA, y el punto de equilibrio cerca de las 11.44 t/ha de FIRA para Sinaloa.
  - **Utilidad del ciclo negativa:** −36 000 MXN/ha con las 4.5 t/ha de la ficha del cultivo, como ya se había anticipado en F3.
- **Hallazgo para F5:** en 100 ha, con jornada de 10 h y 0.2 %/día, el tiempo casi no cuesta. 1+1 pierde 0.4 t en 2 días, así que la flota mínima gana por poco (con cobro por hora y por ha). La flota más grande gana cuando el campo es grande (200 ha con 1+1 son 5 días), cuando la pérdida diaria es alta o cuando la jornada es corta. La sensibilidad de F5 tiene que mostrarlo.
- **Alternativa considerada:** cobrar solo por días completos, como decía el plan; detener la simulación cada noche.
- **Por qué se descartó:** los días completos dan costos absurdos en campos chicos; detener cada noche cambia mucho el simulador para un efecto pequeño (D3).

## 2026-12-01 — Costos y flota F5: recomendación de flota
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F5).
- **Decisión:** `datos/flota.py` y `tools/recomendar_flota.py`, con los cinco pasos de D5:
  1. **Estimación rápida** de todas las flotas hasta 4+4, sin simular: el sistema va al ritmo más lento entre cosechadoras y carros.
  2. **Candidatas:** la mejor estimada y sus vecinas (±1 cosechadora o carro), hasta 4.
  3. **Simulación** de las candidatas con `anticipada_plus` y 3 seeds (decisión de F2).
  4. **Ranking** por ganancia de la cosecha media, con diferencias pareadas por seed e IC 95 %. Si la diferencia contra una más barata no es significativa, se recomienda la más barata y se avisa el empate.
  5. **Sensibilidad:** cada precio × 0.8 y × 1.2 sobre los mismos traces, sin volver a simular.
- **Tres supuestos calibrados con simulaciones** (100 ha y 50 ha, `anticipada_plus`, seed 0):
  - **Eficiencia de campo de la cosechadora, 0.76:** 25.1 t/h contra 32.8 teóricas con 1+1 en 100 ha.
  - **Interferencia, −4 puntos por cada cosechadora extra:** 0.72 con 2+2 y 0.69 con 3+3. Sin ella todas las flotas gastaban las mismas horas-máquina y la estimación dejaba fuera a 1+1, que es la que más gana.
  - **Eficiencia del carro, 0.39 de su ciclo ideal** (ir a la bodega, volver, recibir y descargar): en 6 corridas limitadas por carros, cada carro movió de 38 a 52 t/h, cuando el ciclo ideal daba de 103 a 125 t/h.
  - Con los tres supuestos, la estimación acierta dentro de ±11 % en 12 corridas medidas y nunca se equivoca por más de un día (`tests/test_flota.py`).
- **Resultados** (cobro por hora, ficha `mexico_2026`):

  | Campo | Candidatas simuladas | Recomendada | Ganancia de la cosecha | Siguiente | Tiempo de cálculo (12 procesos) |
  |---|---|---|---|---|---|
  | 50 ha | 1+1, 2+2, 2+1, 3+1 | **1+1** (8.5 h, 1 día) | 990 264 ± 1 584 MXN | 2+2: −12 299 MXN (significativa) | 1 min 54 s |
  | 100 ha | 1+1, 3+2, 1+2, 2+1 | **1+1** (17.8 h, 2 días) | 1 936 584 ± 2 037 MXN | 3+2: −52 650 MXN (significativa) | 5 min 32 s |

  En los dos campos la recomendación no cambia con ningún precio ±20 %.
- **Hallazgo (pendiente de decidir con Joel):** con cobro por hora y 0.2 %/día de pérdida, terminar antes casi no vale dinero. Una flota grande paga lo mismo en horas-máquina, más la interferencia y el tiempo ocioso, y solo se ahorra unas toneladas de pérdida. Por eso gana la flota mínima hasta 200 ha (1+1 en 200 ha son 5 días y ~2 t perdidas, unos 11 000 MXN). El plan suponía que el tiempo costaba más. Lo que haría que costara:
  - un **plazo** (la ventana de cosecha antes de las lluvias o de la siguiente siembra);
  - **pérdidas que crecen** con el retraso (Ohio State: el 90 % de la pérdida llega después de mediados de noviembre);
  - una **renta mínima por día** (el maquilero mueve la máquina de un campo a otro).

  Cualquiera de estos cambia el modelo económico, así que se decide antes de seguir.
- **Alternativa considerada:** simular todas las flotas, sin estimación rápida; recomendar la de mayor ganancia aunque el empate no sea significativo.
- **Por qué se descartó:** simular 16 flotas en 100 ha tomaría ~20 min; ante un empate, la más barata es la decisión prudente para el dueño.

## 2026-12-01 — Costos y flota: el plazo de cosecha como restricción (decidido con Joel)
- **Estado:** DECIDIDO. Responde al hallazgo de F5: sin plazo siempre gana la flota mínima.
- **Decisión de Joel:** el dueño puede tener un plazo fijo (solo consigue rentar las máquinas por 2 días, o tiene que terminar antes de cierta fecha). Una flota que no termina dentro del plazo «no es siquiera una posibilidad».
- **Cómo se implementó** (`datos/flota.py`, `tools/recomendar_flota.py --plazo-dias N`):
  - Los días son jornadas de la ficha de precios (10 h por defecto).
  - Solo entran a las candidatas las flotas que, según la estimación, terminan en el plazo. Si ninguna lo logra, se simulan las más rápidas para confirmarlo.
  - Una flota simulada se descarta si se pasa del plazo **en cualquiera de sus seeds**: es un límite duro, no un promedio.
  - Entre las que alcanzan, el ranking es el mismo de F5. Si ninguna alcanza, no se recomienda ninguna, se muestran las más rápidas y se sugiere alargar el plazo o la jornada, o permitir más máquinas.
  - Con plazo, la sensibilidad a la jornada también cambia qué flotas alcanzan.
- **Resultados** (cobro por hora, 3 seeds):

  | Campo | Plazo | Recomendada | Descartadas por el plazo | Sensibilidad | Tiempo de cálculo |
  |---|---|---|---|---|---|
  | 100 ha | sin plazo | 1+1 (17.8 h, 2 días) | — | no cambia | 5 min 32 s |
  | 100 ha | 1 día | **2+2** (9.5 h); 3+3 y 3+2 no se distinguen | 1+1 no entra a las candidatas (estimada en 18 h) | con jornada de 8 h: 3+3 | 6 min 40 s |
  | 200 ha | 2 días | **4+3** (12.4 h, 3 659 196 ± 172 165 MXN); 3+2 no se distingue | 2+2 (23.0 h) y 2+3 (21.3 h): 3 días | con jornada de 12 h: 2+2 | 26 min* |

  \* En paralelo con la de 100 ha.
- **Por qué un plazo duro y no pérdidas crecientes:** es como decide el dueño («solo tengo la máquina 2 días»), no depende de una curva agronómica incierta y se explica en una línea. Las pérdidas por retraso (0.2 %/día) siguen contando dentro del plazo.
- **Alternativa considerada:** pérdidas crecientes con el retraso (la curva de Ohio State); renta mínima por día.
- **Por qué se descartó por ahora:** cualquiera de las dos se puede sumar después; el plazo resuelve el caso que planteó Joel.

## 2026-12-01 — Costos y flota F6: el servidor recibe el campo, la economía y la recomendación
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F6).
- **Decisión** (`servidor.py`):
  - **`POST /api/simulaciones`** acepta `{"campo": {"largo_m", "ancho_m"}, "cosechadoras", "carros", "seed", "estrategia"}`: G realista sobre el campo generado (F1), con `anticipada_plus` si no se pide otra.
  - **`POST /api/economia`** recibe el mismo cuerpo más `modo` y devuelve `datos.finanzas.economia` de esa corrida, que sale de la caché sin volver a simular. **Va en una ruta aparte y no dentro del trace:** el trace sigue siendo el contrato y no lleva campos nuevos.
  - **`GET /api/campos/limites`:**
    - lado mínimo de 60 m;
    - el límite (200 ha) y el valor por defecto (100 ha) de la ficha de precios;
    - hasta 4 cosechadoras y 4 carros, que son las 8 bases del patio;
    - plazo máximo de 30 días;
    - jornada y modos de cobro.
  - **`POST /api/recomendaciones`** (202, devuelve el `id`) y **`GET /api/recomendaciones/{id}`**:
    - estado: `en_fila`, `corriendo`, `terminada` o `error`;
    - avance (corridas hechas de cuántas), lugar en la fila y, al terminar, el resultado de `datos.flota.recomendar` (con plazo).
- **Una sola recomendación a la vez:** un único hilo trabajador atiende una cola en el orden de llegada, porque cada recomendación ya usa todos los núcleos menos uno. Las recomendaciones viven en memoria y se pierden si el servidor se reinicia.
- **`spawn` en el pool de procesos de `datos.flota.simular`:** el servidor lo llama desde un hilo, y hacer `fork` de un proceso con hilos puede trabarse.
- **Verificado:**
  - con uvicorn real: una recomendación de 6 ha con plazo de 1 día pasa de `en_fila` a `terminada` con su avance (4/4);
  - pruebas en `tests/test_servidor.py`: límites, campo generado e inválido, economía con la simulación real, fila en orden, avance, error y 404.
- **Alternativa considerada:** meter la economía dentro del trace; un hilo por recomendación.
- **Por qué se descartó:** la economía depende de precios que cambian, no de la simulación; con un hilo por recomendación esperando un mismo candado, no se respeta el orden de llegada.

## 2026-12-01 — Costos y flota F7: dashboard económico y de flota
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F7).
- **Decisión:** `viz/dashboard_finanzas.py` genera una página HTML sola: estilo del dashboard de las corridas (`viz/dashboard.py`), gráficas PNG incrustadas, sin archivos ni red, así que se puede compartir o imprimir. No hace cuentas propias: muestra lo que devuelven `datos.finanzas.economia` y `datos.flota.recomendar`.
  - **Una simulación:**
    - 9 indicadores: días, costo de cosechar (por ha y por t), ganancia y margen, valor del grano, utilidad del ciclo, punto de equilibrio, grano perdido, diésel y ritmo;
    - desglose de costos, toneladas por día con lo perdido y ocio por máquina.
  - **Una recomendación:**
    - la flota recomendada, con su ganancia ± IC, costo y tiempo, y la nota de empate;
    - la gráfica de ganancia contra horas, con la línea del plazo y las flotas descartadas;
    - la tabla de flotas con su estimación, las descartadas por el plazo y la sensibilidad.
  - **Las dos:** el origen de cada precio (cita y fecha de la fuente, o el supuesto).
  - **Servidor**, para que Unity la abra con `Application.OpenURL` (F8):
    - `GET /dashboard/{id}`: la página de una recomendación; mientras corre, una página que se recarga cada 5 s con el avance (202);
    - `GET /dashboard/simulacion?largo_m=&ancho_m=&cosechadoras=&carros=&seed=&modo=`: la página de una corrida.
- **Gráficas:**
  - una sola serie por gráfica (el verde del dashboard), con rejilla tenue y etiquetas selectivas;
  - la flota recomendada se distingue por forma (rombo) y por su etiqueta, no solo por color;
  - cada gráfica tiene al lado su tabla con los mismos datos;
  - las barras de toneladas por día tienen un ancho tope (al menos 5 lugares), porque con una sola jornada la barra llenaba todo.
- **Alternativa considerada:** gráficas interactivas en SVG con tooltips; meter el dashboard en Unity.
- **Por qué se descartó:** el dashboard de las corridas ya usa PNG incrustado y debe abrirse sin servidor e imprimirse; Joel pidió elegir en Unity y ver el detalle en el navegador.

## 2026-12-01 — Costos y flota F8: panel «Campo nuevo» en Unity
- **Estado:** DECIDIDO (plan `docs/planes/plan_finanzas_flota.md`, F8; GioMax102/harvest-simu-visualization #15).
- **Decisión:** Unity arma las peticiones y muestra los resultados; el servidor simula, hace las cuentas y recomienda.
  - **Botón «Campo nuevo»** en la barra superior, que abre el panel.
  - **El panel:** largo, ancho, plazo (vacío = sin plazo), cosechadoras y carros, con las hectáreas y las horas de cosecha del plazo a la vista.
  - **Botones:**
    - **Simular:** `POST /api/simulaciones` con `campo`, y reproduce la corrida.
    - **Recomendar flota:** `POST /api/recomendaciones`, y consulta el avance cada 2 s.
    - **Reproducir recomendada:** simula la flota recomendada.
    - **Dashboard:** abre `/dashboard/…` con `Application.OpenURL`.
  - **Validación antes de pedir nada,** con los límites de `/api/campos/limites`. Los errores del servidor (`detail` de FastAPI) se muestran legibles.
- **Construcción:** la lógica pura está en `FieldRequests` (sin red ni Unity: EditMode) y el panel en `FieldPanel`. `HarvestHudBuilder` construye el panel, y `Harvest Sim > Agregar panel Campo nuevo` lo agrega a la escena sin reconstruir el HUD: 298 objetos nuevos, ninguno quitado.
- **Verificado:**
  - EditMode 108/108 y PlayMode 14/14;
  - una prueba PlayMode de punta a punta con el servidor real: simula 6 ha y recomienda con plazo de 1 día, en 5.6 s; se omite si no hay servidor;
  - la captura con `-captureHud` (`docs/figuras/finanzas/unity_campo_nuevo.jpg`).

![Panel «Campo nuevo» en Unity](figuras/finanzas/unity_campo_nuevo.jpg)

- **Alternativa considerada:** que Unity calcule la economía o la estimación; reconstruir todo el HUD con «Actualizar escena realista».
- **Por qué se descartó:** Python es la única fuente de verdad; reconstruir el HUD reescribe la escena entera y la iluminación.

## 2026-12-01 — Bot de Telegram y sesiones en tiempo real (M4): decisiones de diseño con Joel
- **Estado:** DECIDIDO, todavía sin implementar.
  - Guía del bot: `docs/guia_bot_telegram.md`.
  - Plan del servidor: `docs/planes/plan_tiempo_real.md`.
- **Contexto:** otra parte del equipo quiere agentes que hablen con el usuario por Telegram y controlen la simulación en tiempo real. Hoy el servidor solo entrega corridas terminadas y recomendaciones en segundo plano.
- **Decisiones** (Joel eligió en cada caso la opción recomendada):
  1. **El bot vive en la carpeta `bot/` de este repo,** con sus propias dependencias, sin tocar las del núcleo ni su CI. Alternativa descartada: un repo aparte, sin CI compartido y con cambios de API coordinados entre dos repos.
  2. **Primero comandos, después un modelo de lenguaje como opción.** El modelo solo traduce lo que escribe el usuario a llamadas a la API y contesta con sus datos. Alternativas descartadas: el modelo desde el inicio (costo y riesgo de inventar números); solo comandos.
  3. **El tiempo real va por WebSocket,** en los dos sentidos. Alternativas descartadas: consultas HTTP periódicas; Server-Sent Events (un solo sentido).
  4. **Comandos:** pausar, reanudar, velocidad, cambiar estrategia e inyectar fallas. Agregar o quitar máquinas a mitad de la corrida queda para después.
  5. **Varias sesiones a la vez, con un tope** (4 por defecto), cada una en su proceso.
  6. **Los comandos que cambian el resultado se registran como eventos `COMANDO` en el trace,** en una versión que solo se escribe si hubo alguno (la 2.6, coordinada con `docs/planes/plan_eventos_nivel1.md`, o la 2.7 si los eventos ya publicaron la 2.6). Así la corrida se reproduce con la seed y los comandos. Pausar y la velocidad no se registran. Alternativa descartada: un log aparte del servidor, que deja la corrida sin poder reproducirse ni validarse.
  7. **Unity en vivo en una segunda etapa,** con el contrato diseñado desde el inicio pensando en él.
  8. **El modo en tiempo real sirve para todos los escenarios;** las pruebas y la demo empiezan con G real y un campo de 6 ha.
- **Medido para el plan:** `anticipada_plus` corre a ~4 500 ticks/s en A, ~255 en G, ~180 en G real (1.44 s de campo por tick, después de #64) y ~120 en 100 ha. En G real cabe desde ×1 (tiempo real) hasta unas 250 veces más rápido.
- **Coordinación con `docs/planes/plan_eventos_nivel1.md` (Oswaldo, 1 dic):** ese plan ya diseña las averías y los obstáculos nuevos (`DESCOMPUESTO`, `mundo.aplicar_evento`, `FALLA`) y deja como «nivel 2» meterlos en vivo. El plan de tiempo real es ese nivel 2: las averías y los obstáculos que pide el usuario usan `aplicar_evento`, no un mecanismo propio.
- **Hecho ahora:** `.env` en `.gitignore`, para que el token del bot nunca se suba.

## 2026-12-01 — Selector de escenarios, S1: catálogo de títulos y descripciones
- **Estado:** DECIDIDO (plan `docs/planes/plan_selector_escenarios.md`).
- **Decisión:**
  - `config/catalogo_escenarios.json` guarda, por escenario: título, descripción, grupo (`principal`, `estudio` o `prueba`), orden, si es el recomendado, duración aproximada y estrategia sugerida. También el título y la descripción de cada estrategia.
  - Lo lee solo el servidor (`servidor.cargar_catalogo`).
  - `GET /api/escenarios` sale ordenado por grupo y orden, con esos campos más `con_azar`.
  - Si un escenario tiene azar lo calcula `servidor.tiene_azar` a partir de la configuración: incertidumbre distinta de cero, o un cultivo de G realista con `cv_rendimiento > 0`.
- **Por qué un archivo aparte:** `cargar_config` rechaza llaves desconocidas, y la configuración entra completa al trace. Poner los textos en cada escenario cambiaría los bytes de A–F.
- **Por qué no se renombran los escenarios:** sus nombres internos están en documentos, experimentos, tablas Q, traces exportados y pruebas. El título resuelve el problema sin romper nada de eso.
- **Por qué el azar se calcula:** escrito a mano se desincronizaría. Una prueba compara dos semillas en A y E (iguales) y en F (distintas).
- **Compatibilidad:** los campos se agregan; un cliente viejo sigue funcionando. Un escenario sin entrada sale con su nombre como título, y una prueba exige que todos tengan entrada.

## 2026-12-01 — Selector de escenarios, S2: Unity muestra títulos y manda el Id interno
- **Estado:** DECIDIDO (plan `docs/planes/plan_selector_escenarios.md`; harvest-simu-visualization #19).
- **Decisión:**
  - `ScenarioCatalog` (Unity) lee los textos de `/api/escenarios`. El selector muestra el título con su grupo al frente, pero **manda el Id interno** (`SelectedScenarioId`, `SelectedStrategyId`). Antes `TraceClient.Simulate` usaba el texto de la opción, que ahora es el título.
  - Al cargar se eligen el recomendado y su estrategia sugerida.
  - Las estrategias llevan su nombre simple, y un tooltip muestra qué hacen y su nombre interno.
  - La sección «ESCENARIO» del panel dice qué es, cuánto tarda y si la semilla cambia el resultado.
  - La semilla se desactiva cuando el escenario no tiene azar.
  - Al abrir, la escena muestra G real con `anticipada_plus`: el trace de `g_real` se regeneró después de #64.
- **Detalle encontrado al probar:** el selector de la escena traía `escenario_a` como opción de relleno, y el código lo tomaba por una elección previa, así que no elegía el recomendado. Ahora solo cuenta como elección previa lo que vino de un catálogo.
- **Ajustes visuales, revisados con capturas a 1600 × 900:**
  - selectores más anchos (300 y 260 px), con el texto en un renglón cortado con «…»;
  - lista desplegada de 430 px, para leer los títulos completos;
  - el subtítulo del encabezado cortado con «…» para que no se encime con los selectores.
- **Compatibilidad:** sin servidor, o con uno viejo, se ven los nombres internos, como antes. La escena se actualiza con `Harvest Sim > Actualizar selector de escenarios`, sin reconstruir el HUD.

## 2026-12-02 — RF: resultados regenerados después de #64
- **Estado:** HECHO (no cambia código; solo `docs/resultados_finanzas.md`, el README y el estado).
- **Qué se hizo:** se volvieron a correr las 7 recomendaciones de la tabla (25, 50, 100 y 200 ha, con y sin plazo) con el código que ya incluye #64 (obstáculos, vueltas en K, descarga en marcha a tasa real).
- **Qué cambió:**
  - 100 ha en 1 día: de 2+2 a **3+3**. 2+2 ahora tarda 10.09 h (antes 9.5 h) y ya no cabe en la jornada de 10 h; el plazo es duro, así que queda fuera aunque sea por minutos.
  - 200 ha en 2 días: de 4+3 a **3+2**, con 4+3 empatada (−5 632 MXN, no significativa); gana la de menor costo de cosechar, como dice la regla de empate.
  - Sin plazo sigue ganando 1+1 en los cuatro tamaños, con algo más de horas (100 ha: de 17.8 a 18.8 h; 200 ha: de 41.8 a 45.7 h).
- **Lo que no se cambió, y por qué:**
  - **La calibración de la estimación** (0.76, 0.04 y 0.39) ahora se queda corta hasta 34 % en 200 ha. Con varias cosechadoras es optimista: no deja fuera flotas que alcanzan, solo gasta candidatas. Con una sola puede ser pesimista hasta 7 %. Recalibrarla cambia código y qué candidatas se simulan; queda como seguimiento en `docs/estado_y_pendientes.md` §4.1.
  - **El tiempo de cálculo** subió unas tres veces (200 ha: ~85 min). Queda como seguimiento; primero hay que medir qué parte de #64 lo explica.

## 2026-12-02 — Tiempo real T0–T4 y dashboard web en Firebase
- **Estado:** HECHO (rama `oswaldo/dashboard-tiempo-real`; plan `docs/planes/plan_tiempo_real.md`).
- **T0:** `simulacion.Simulacion` avanza un tick con `paso()`. `ejecutar` la usa y da el mismo trace byte a byte: `test_regresion.py` y `test_regresion_g.py` pasan sin cambiar las huellas. La política se copia al crear la simulación, para que un comando no toque la config de quien llama.
- **T1 (parcial):** comandos que cambian el resultado (`comandos.py`): `estrategia` (las 4 de coordinación; las aprendidas se rechazan) y `falla_mensajes` (retraso de mensajes, temporal con `ticks`). Se aplican al inicio del tick siguiente, quedan como evento `COMANDO` y en `config.comandos`, y `ejecutar(config, comandos=...)` repite la corrida con la misma huella. Las averías y los obstáculos (T2) siguen esperando a `plan_eventos_nivel1.md`.
- **Versión del trace (D3), decidido aquí:** `COMANDO` **no sube la versión**. Es un evento opcional aceptado desde la 2.2, y un trace con comandos conserva la versión de su escenario. La 2.6 obligaría a traer los campos de la 2.5 (`segundos_por_tick`) en escenarios que no los tienen. Sin comandos nada cambia. Unity (`TraceLoader`) acepta el evento.
- **T3–T4:** `sesiones.py` (un proceso por sesión con `spawn`, reloj, lotes de ticks a ~20 mensajes/s, tope `HARVEST_SESIONES_MAX`, cierre por inactividad, sincronía para el observador tardío) y las rutas `/api/sesiones…` y `WS /ws/sesiones/{id}` en `servidor.py`. Mensaje extra respecto al plan: `sincronia` (tick, agentes, celdas cosechadas y comandos al conectarse tarde).
- **Dashboard web (`web/`):** Vite, React, TypeScript, Tailwind y shadcn, en Firebase Hosting (`harvest-db977`). Python es el único que escribe en Firestore (`publicar.py`, `tools/publicar_firestore.py`, `POST /api/publicar`), con una cuenta de servicio fuera del repo; el navegador solo lee. Lo que es en vivo (sesiones, simulador, recomendaciones) va directo al servidor local, con CORS para el dominio de Firebase y el encabezado de Private Network Access.
- **Bot de Telegram:** sigue siendo de otra parte del equipo. La integración nueva es `POST /api/actividad` (con `X-Harvest-Token` si se define `HARVEST_BOT_TOKEN`), que el dashboard muestra en su página «Telegram». Detalle en `docs/guia_bot_telegram.md` §10.
- **`/api/salud`:** `schema_version` se queda en "2.2" (Unity viejo la compara); se agregan `schema_version_max`, `schema_versiones`, `sesiones` y `firestore`.

## 2026-12-02 — Bot de Telegram (Fase 1): `python-telegram-bot` sobre la REST API existente
- **Estado:** DECIDIDO e implementado en `bot/` (`docs/guia_bot_telegram.md`, Fase 1).
- **Quién:** Ilan Narváez.
- **Decisión:**
  1. **Construir la Fase 1 únicamente sobre la REST API existente**, sin implementar WebSockets ni modificar el servidor ni la simulación. Los objetivos principales (iniciar simulaciones, obtener métricas, costos en MXN, recomendar flotas con avance y compartir el dashboard) quedan cubiertos por completo con las rutas REST actuales; los WebSockets (`docs/planes/plan_tiempo_real.md`, M4) quedan reservados para control interactivo en vivo y Unity en tiempo real.
  2. **Librería:** `python-telegram-bot==21.10` con `httpx==0.28.1` y `python-dotenv==1.0.1`, en `bot/requirements.txt` separado del simulador y con un job independiente en `.github/workflows/ci.yml`.
  3. **Comandos y prioridad:** `/estado`, `/ayuda` (y `/start`) como base de verificación, seguidos de `/escenarios` (con botones inline para inspeccionar y correr), `/correr`, `/campo` (validando límites antes de simular) y `/recomendar` (editando un único mensaje con el avance cada 3 s solo cuando el texto cambia).
  4. **Formato en texto plano:** los mensajes se envían sin `parse_mode` Markdown para evitar errores de escape con identificadores con guiones bajos (`escenario_g_real`, `anticipada_plus`) y URLs con parámetros; las unidades se formatean para el usuario (`$MXN` con comas, horas a 1 decimal, hectáreas y toneladas).
  5. **Seguridad:** `CHATS_PERMITIDOS` es obligatorio al arrancar (`bot/harvest_bot/principal.py` rechaza iniciar sin al menos un `chat_id`) y se opera por *long polling*, manteniendo el servidor solo en `127.0.0.1`.
- **Alternativas consideradas:**
  - implementar primero WebSockets (`plan_tiempo_real.md`) antes del bot;
  - usar `aiogram` en lugar de `python-telegram-bot`;
  - formatear respuestas con `MarkdownV2`;
  - permitir acceso abierto si `CHATS_PERMITIDOS` está vacío.
- **Por qué se descartaron:**
  - Telegram limita las ediciones de mensaje a una cada pocos segundos y no aprovecha el streaming tick a tick de WebSockets; el costo de refactorizar `simulacion.py` y coordinar eventos de nivel 1 no es necesario para lanzar corridas y ver resultados.
  - `python-telegram-bot` tiene API asíncrona madura, `concurrent_updates(True)` integrado y pruebas limpias sin red.
  - `MarkdownV2` rompe fácilmente ante guiones bajos, puntos y URLs; el texto plano estructurado es más confiable.
  - Sin lista blanca de chats, cualquiera podría lanzar recomendaciones de hasta 30 min y saturar la máquina.


## 2026-12-02 — Bot de Telegram: integración a `development` con seis correcciones
- **Estado:** HECHO (plan `docs/planes/plan_integrar_bot.md`).
- **Decisión:**
  1. Se integra `branch-ilan` con un merge que conserva sus commits. El conflicto en este archivo se resolvió dejando las dos entradas del 2 de diciembre.
  2. Las dependencias del bot viven solo en `bot/requirements.txt`. Se quitan `python-telegram-bot` de `pyproject.toml`, `dotenv==0.9.9` de `requirements.txt` y `uv.lock`, porque el proyecto se instala con pip.
  3. El dashboard se manda como **archivo HTML adjunto**: en `/campo` siempre y en `/recomendar` al terminar.
  4. `/campo` llama solo a `/api/economia`.
- **Alternativas:**
  - para el punto 2, dejar la dependencia en `pyproject.toml`;
  - para el punto 3, una variable `HARVEST_URL_PUBLICA` para ligas públicas.
- **Por qué:**
  - **Punto 2:** con la dependencia en `pyproject.toml`, cualquier `pip install -e .` (el CI de la simulación, quien solo simula) instalaría el bot.
  - **Punto 3:**
    - las ligas apuntan a `127.0.0.1`, que no existe desde el celular;
    - exponer el servidor para que abran no es seguro;
    - la página es autocontenida (gráficas en base64, ~50 KB) y abre sin conexión.
  - **La liga se queda:** en la computadora del servidor sí funciona, y el texto lo aclara.
  - **Punto 4:** `/api/economia` ya simula el campo si no está en la caché, así que descargar el trace completo para tirarlo no aporta nada.

## 2026-12-03 — Flota por plazo para cosechar en los mapas reales (El Pueblito y medio círculo)
- **Estado:** DECIDIDO (rama `oswaldo/flota-mapas-reales` en los dos repos).
- **Pedido:** en los dos mapas principales, poner antes de simular el plazo que hay para cosechar antes de que el grano se eche a perder (en la vida real, por ejemplo 2 semanas, con 8 h de trabajo al día), estimar con eso cuántas cosechadoras y carros usar, y simular con esos.
- **Por qué no se usó la recomendación de F5 tal cual:** es para campos rectangulares generados, con plazo en días y 3 seeds por flota. Los dos mapas se cosechan en 1 a 5 h, y El Pueblito tarda ~40 s por corrida.
- **Decisión:**
  - **Estimación por mapa:** `datos/flota.py` (`estimar_en_mapa`) usa el modelo de `estimar` con el área de campo del mapa y la distancia media (Manhattan) de la bodega a cada celda de campo. Las eficiencias y la interferencia están calibradas por mapa (`CALIBRACION_MAPAS`).
  - **Plazo:** en días (o en horas de trabajo). Cada día son las horas de la jornada del escenario (`real.jornada_max_s`, 8 h): 14 días son 112 h. La corrida no se detiene de noche: los días salen de las horas, como en `datos/finanzas.py` (D3).
  - **Criterio:** la flota de mayor ganancia que termina dentro del plazo, con la misma cuenta que `estimar` (`_cuentas`) y días de 8 h: el grano menos lo que se pierde por cada día de retraso (`perdida_por_dia`), menos la renta por hora y el diésel. Así un plazo largo no premia terminar tarde: cada día de más cuesta grano.
  - **Verificación** (`flota_para_limite`):
    - simula la elegida;
    - con lo que se equivocó (horas simuladas / estimadas) corrige las demás estimaciones;
    - si se pasó del plazo, prueba la siguiente mejor que alcanza; si sobró tiempo y una mejor alcanzaría, la prueba también;
    - hasta 3 corridas. Una corrida que no entrega todo (atorada o en el tope de 8 h) no alcanza.
  - **Servidor:** `POST /api/flota_por_plazo` solo para los escenarios con `"flota_por_plazo": true` en el catálogo, con `plazo_dias` (hasta 30) o `limite_h`. `/api/escenarios` da `horas_por_dia` para mostrar la conversión antes de simular. Si una flota pasaría de la jornada, su corrida lleva un tope más largo en los `cambios`. Las corridas quedan en la caché: el trace se pide después a `/api/simulaciones` con los `cambios` de la respuesta, sin volver a simular.
  - **Unity:** campo «Plazo para cosechar» en la sección «ESCENARIO», solo en esos escenarios («2 semanas», «14 días», «14»; también «5 h» o «1:30»). Con plazo, **Simular** usa esa ruta; vacío, todo sigue como antes. Lógica pura en `FleetDeadline` (EditMode); `Harvest Sim > Agregar plazo para cosechar (flota)` lo agrega a la escena.
  - **En estos dos mapas el plazo en días no obliga a rentar más:** hasta 1+1 termina el primer día (5.0 h y 2.4 h). Con 2 semanas gana 2+1, que termina en la mitad del tiempo y cuesta casi lo mismo por la renta por hora; 1+1 queda unos 270 MXN abajo. La respuesta lo marca con `sobra_plazo` y Unity lo dice. El plazo cambia la flota cuando es de horas.
- **Calibración** (barrido del 2026-12-03, anticipada_plus, seed 0, horas simuladas):

  | Flota | Medio círculo | El Pueblito |
  |---|---|---|
  | 1+1 | 2.38 | 5.01 |
  | 2+1 | 1.33 | 2.98 |
  | 2+2 | 1.25 | 2.58 |
  | 3+1 | 1.00 | 2.09 |
  | 3+2 | 1.01 | 1.90 |
  | 4+1 | 0.97 | 1.99 |
  | 4+2 | 0.75 | 1.55 |
  | 4+3 | 0.72 | 1.53 |

  - Con 1 cosechadora, 2 o 3 carros no adelantan (descarga en marcha en el medio círculo; en El Pueblito el carro sobra).
  - **Ajuste:**
    - medio círculo: eficiencia 0.81, carro 0.36 e interferencia 0.08 (error medio 3.1 %, máximo 8.2 %);
    - El Pueblito: 0.70, 0.38 y 0.06 (2.2 % y 10.9 %);
    - sin calibrar, los valores del campo generado daban 5.8 % y 9.8 % de error medio.
- **Hallazgo — con 4 carros el medio círculo se atora:** 1+4, 2+4, 3+4 y 4+4 no terminaron en más de 10 min (las demás tardan 11–39 s). La que llegó al tope de 20 000 ticks (8 h) entregó 0 de 62 612 kg; las otras se detuvieron antes. Por eso `max_carros` = 3 en los dos mapas. En El Pueblito no se midió con 4 carros. Queda en `docs/estado_y_pendientes.md`.
- **Verificado con el simulador real** (servidor en otro puerto, cuando el plazo era solo en horas y el criterio la renta; con plazos de horas la elección es la misma):

  | Mapa | Plazo | Flota elegida | Horas simuladas | Tiempo de respuesta |
  |---|---|---|---|---|
  | Medio círculo | 1.5 h | 2+1 | 1.33 h | 14 s |
  | Medio círculo | 0.9 h | 4+2 | 0.75 h | 12 s |
  | El Pueblito | 2 h | 3+2 | 1.90 h | 72 s |

  Las tres acertaron al primer intento, y el trace de la flota elegida salió de la caché en 0.5 s.
  - Pruebas: `tests/test_flota.py` (estimación contra las 15 corridas medidas, elección y verificación con simulación falsa) y `tests/test_servidor.py`.
  - Unity: EditMode 173/173 (28 nuevas en `FleetDeadlineTests`) y PlayMode 19/19.
- **De paso, el panel lateral de Unity va en pestañas** (pedido del mismo día): Escenario (descripción y plazo), Agentes, Campo (avance y resultados del archivo), Eventos y Leyenda, una página a la vez (`SidePanelTabs`). Antes todo iba en una sola columna larga. `Harvest Sim > Panel lateral en pestañas` reparte las secciones que ya existen, sin cambiar las referencias del HUD; la prueba PlayMode `SidePanelShowsOneTabAtATime` recorre las cinco.

![Plazo para cosechar en Unity](figuras/finanzas/unity_plazo_para_cosechar.jpg)

- **Alternativa considerada:**
  - solo estimar, sin simular;
  - usar `recomendar` con 3 seeds y ganancia;
  - una tabla medida de las 16 flotas.
- **Por qué se descartó:**
  - solo estimar puede errar hasta 11 % y dejar la cosecha fuera del plazo;
  - `recomendar` tarda minutos por las seeds;
  - una tabla medida deja de servir al cambiar la simulación, mientras que la estimación con verificación se corrige sola.
