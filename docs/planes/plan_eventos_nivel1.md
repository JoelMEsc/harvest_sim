# Plan: eventos durante la cosecha (nivel 1): averías y obstáculos nuevos

> **Estado: propuesta, sin empezar.** 1 de diciembre de 2026. Falta que la revisen Oswaldo y Joel. Las decisiones
> abiertas están en la sección 10.

## Qué se quiere

Que pasen cosas a media cosecha y que la simulación reaccione:

1. **Averías.** Un carro o una cosechadora se descompone, se queda parado un tiempo y luego sigue.
2. **Obstáculos nuevos.** Aparece algo en el terreno (un charco, una piedra, un tramo de camino cerrado) y las
   máquinas lo tienen que rodear. Si cae sobre cultivo, ese grano se pierde.

Las dos cosas sirven para la pregunta de fondo del proyecto: **¿qué estrategia de despacho aguanta mejor cuando
algo sale mal?** Por eso los eventos pueden ser programados (para ver un caso concreto en Unity) o aleatorios
con seed (para comparar estrategias con 20 seeds, igual que la incertidumbre).

### Qué entra y qué no

| Entra (nivel 1) | No entra |
|---|---|
| Eventos en la config: programados por tick o aleatorios con seed | Que el usuario meta eventos desde Unity mientras ve la simulación (nivel 2) |
| Averías de carro y de cosechadora, con duración | Rescate: que otro vehículo remolque o vacíe al averiado |
| Obstáculos que aparecen, permanentes o temporales | Clima, lluvia o cambios de rendimiento a media cosecha |
| Reparto de la zona de una cosechadora averiada a la otra | Comprar o rentar máquinas nuevas a media cosecha |
| Trace 2.6, métricas de resiliencia y experimento de robustez | Cambiar cómo se aprende el despacho (M1); solo se reentrena |

**Nivel 2 después.** Todo pasa por una sola entrada, `mundo.aplicar_evento(evento, tick)`. Así, el nivel 2 solo
tendrá que llamarla desde el servidor cuando Unity lo pida, sin cambiar la lógica.

## 1. Qué supone hoy el código (y hay que romper)

| Supuesto | Dónde | Qué pasa con un evento |
|---|---|---|
| Los obstáculos no cambian | `mundo.obstaculos` y `_fijas_todos` son `frozenset` | Hay que poder agregar y quitar celdas |
| La cobertura se calcula una vez | `mundo._calcular_zonas` → `_cobertura_hileras` → `cobertura.secuencia_alcanzable` | Un obstáculo sobre cultivo, o una cosechadora averiada mucho tiempo, obligan a recalcular lo que falta |
| Cada cosechadora tiene su zona fija | `mundo._zonas`, `mundo.camino(agente)` | Para repartir la zona de una averiada hay que pasar celdas de una cosechadora a otra |
| El grano total es fijo | `mundo.grano_total`; `_terminado` exige `entregado == grano_total` | El grano bajo un obstáculo nuevo se pierde: hay que restarlo o la corrida nunca termina |
| Un carro contratado siempre cumple | Contract Net en `cosechadora.py` (SOLICITUD → PROPUESTA → ACEPTACION) | No hay mensaje para «ya no puedo»: un carro averiado dejaría a la cosechadora esperando para siempre |
| Asignación directa fija | `Cosechadora._carro_asignado`: cosechadora j → carro ((j − 1) mod n) + 1 | Si ese carro está averiado, la cosechadora se queda sin carro |
| Estados conocidos | `formato.ESTADOS_COSECHADORA` y `ESTADOS_CARRO` | Falta `DESCOMPUESTO` |

Lo que **ya funciona** y se aprovecha:
- Un agente quieto ya reserva su celda todo el horizonte (`QUIETA` en `cosechadora.py`, y lo equivalente en
  el carro), así que los demás rodean a un averiado sin cambios.
- Un plan que pisa una celda bloqueada se invalida solo (`_plan_vigente`).
- La subasta ya tiene `RECHAZO` con motivo, y `reintento_subasta`.
- `cobertura.secuencia_alcanzable` ya cosecha sin cruzar cultivo, y desde el 1 de diciembre rodea obstáculos
  con su cabecera. Es la base para recalcular lo que falta.
- Cada fuente de azar tiene su generador (`mundo.azar(fuente)`), así que los eventos aleatorios no mueven las
  demás secuencias.

## 2. Configuración

Una sección opcional `eventos`. Sin ella, nada cambia: A–G dan exactamente lo mismo (regresión).

```json
"eventos": {
  "programados": [
    {"tick": 2000, "tipo": "averia", "agente": "carro_1", "duracion": 1250},
    {"tick": 3500, "tipo": "obstaculo", "celdas": [[40, 20], [41, 20]], "duracion": null, "causa": "piedra"}
  ],
  "averias_aleatorias": {
    "cosechadora": {"mtbf": 30000, "duracion": {"minimo": 600, "maximo": 2500}},
    "carro":       {"mtbf": 40000, "duracion": {"minimo": 400, "maximo": 1800}}
  },
  "obstaculos_aleatorios": {"por_hora": 0.2, "tamano": [1, 3], "duracion": {"minimo": 300, "maximo": 1500},
                            "sobre": "rastrojo_o_camino"}
}
```

- **Unidades:** en ticks. Con `real`, también se aceptan `_s` (por ejemplo `duracion_s`, `mtbf_s`, `tick_s`) y se
  convierten con `segundos_por_tick`, igual que `horizonte_s`.
- **`duracion: null`** quiere decir permanente.
- **Averías aleatorias:** cada agente sortea el tiempo hasta su siguiente avería con una exponencial de media
  `mtbf`, contando **solo los ticks en que trabaja** (fuera de su base). Las máquinas se descomponen por uso, no
  por estar estacionadas. Usa el generador `averias:<agente>`.
- **Obstáculos aleatorios:** un proceso de Poisson de `por_hora`. Cada uno ocupa 1 a 3 celdas vecinas, en celdas
  libres del tipo `sobre`. Usa el generador `obstaculos`.
- **Validación al cargar:** agentes que existan, celdas dentro del mapa y ticks dentro de `max_ticks`. Un
  obstáculo programado no puede dejar la bodega sin conexión con los lotes (se prueba con un BFS por camino y
  rastrojo). Si no se cumple, `ValueError` con un mensaje claro, como el resto de `config.py`.

**Valores sin fuente.** Los MTBF y las duraciones de arriba son ejemplos. La fase E0 busca datos (ASABE EP496 y
D497 traen confiabilidad y costos de reparación de maquinaria; falta ver si dan tiempo entre fallas de una
cosechadora). Lo que no tenga fuente se marca como supuesto y se barre en un experimento de sensibilidad, como
en `plan_g_realista.md`.

## 3. Averías

### 3.1 Estado nuevo `DESCOMPUESTO`

Al empezar la avería, el agente guarda su estado anterior y pasa a `DESCOMPUESTO`:
- no se mueve, reserva su celda todo el horizonte (entra a `QUIETA`) y no gasta combustible (motor apagado);
- conserva su carga: el grano sigue en la tolva o en el carro;
- al terminar, vuelve a **replanear desde donde está**, no al estado guardado tal cual. Por ejemplo, un carro
  que iba a una cita vuelve a `YENDO_A_COSECHADORA` y recalcula la ruta.

### 3.2 Qué pasa según lo que estaba haciendo

**Carro averiado:**

| Estaba en | Qué hace el carro | Qué hace la cosechadora |
|---|---|---|
| `EN_BASE`, `REGRESANDO_A_BASE` | Nada más | — |
| Subasta abierta (ofertó, no lo han elegido) | Retira su oferta: `RECHAZO` con motivo `averia` | Elige entre los demás o vuelve a convocar |
| Contratado: `YENDO_A_COSECHADORA` o `ESPERANDO_TRANSFERENCIA` | Envía **`FALLA`** (nuevo, performativa *failure* de FIPA) con el servicio | Libera el servicio y vuelve a pedir carro de inmediato (sin esperar `reintento_subasta`) |
| `TRANSFIRIENDO` (detenida) | Corta la transferencia: lo que ya pasó, pasó | Recibe `FALLA`; queda con lo que no alcanzó a pasar y vuelve a pedir |
| `RECIBIENDO_EN_MARCHA` | Igual que arriba | Deja de pasar grano, sigue cosechando y vuelve a pedir |
| `YENDO_A_BODEGA`, `DESCARGANDO` | Se queda con su grano hasta que lo reparen; la descarga se reanuda | — |
| Asignación directa | — | Mientras su carro asignado esté averiado, usa el siguiente carro libre en orden de id |

Mientras está averiado, el carro responde `RECHAZO` (motivo `averia`) a toda solicitud. El despacho aprendido
(M1) ya cuenta `carros_libres`: un averiado no cuenta como libre.

**Cosechadora averiada:**

| Estaba en | Qué pasa |
|---|---|
| `COSECHANDO`, `YENDO_A_CAMPO` | Se detiene en su celda; si tenía carro contratado, le manda `FALLA` y el carro queda libre |
| `LLENA_ESPERANDO` con carro en camino | Igual: `FALLA` al carro (no hay a quién pasarle hasta que la reparen) |
| `TRANSFIRIENDO` | Se corta; el carro recibe `TRANSFERENCIA_TERMINADA` con lo que alcanzó a recibir |
| `EN_BASE`, `REGRESANDO_A_BASE` | Se queda parada; al repararse sigue |

### 3.3 Repartir la zona de una cosechadora averiada (relevo)

Si la avería va a durar más que `relevo_desde` (decisión 10.2; propuesta: lo que tarda la otra cosechadora en
terminar su zona), las celdas pendientes de la averiada **pasan a la otra**:
1. Las celdas en pie de la zona de la averiada se juntan por lote.
2. Para cada lote se recalcula la cobertura de lo que falta (sección 4.3), con lo ya cosechado como rastrojo.
3. Se agregan al final del camino de la cosechadora que releva, con el orden de `_calcular_zonas`: primero el lote
   más cercano por camino.
4. Si la averiada se repara antes de que la otra llegue a esas celdas, se las devuelve. Si la otra ya empezó un
   lote, ese lote se queda con ella.

Esto es lo más delicado del plan. Por eso va en su propia fase (E4), después de que las averías de carro
funcionen.

## 4. Obstáculos nuevos

### 4.1 Al aparecer

`mundo.aplicar_evento({"tipo": "obstaculo", "celdas": [...]})`:
1. **Si hay un agente en una de las celdas:** el obstáculo se pospone hasta que la celda quede libre (decisión
   10.3). No se mueve a nadie a la fuerza.
2. Las celdas pasan a bloqueadas (`obstaculos_dinamicos`, que se suman a `_fijas_todos`).
3. **Cultivo en pie bajo el obstáculo:** si es permanente, ese grano se pierde. Se resta de `grano_total` y se
   registra como perdido, así `_terminado` sigue funcionando. Si es temporal, esas celdas quedan pendientes
   hasta que se quite.
4. Si el obstáculo toca lo que le falta cosechar a una cosechadora, se recalcula su recorrido desde donde va
   (4.3).
5. Los planes de traslado que lo crucen se invalidan solos (`_plan_vigente`).
6. Las celdas de cabecera que dependen del obstáculo (su anillo nuevo) se agregan a `mundo.cabecera`, para que
   las métricas `entradas_de_lado` y `vueltas_instantaneas` sigan midiendo bien.

### 4.2 Al quitarse (temporales)

Las celdas vuelven a estar libres. Si había cultivo en pie, se recalcula la cobertura del lote con esas celdas
de vuelta.

### 4.3 Recalcular lo que falta de un lote (pieza compartida)

La usan el relevo (3.3) y los obstáculos (4.1 y 4.2). Es una función de `mapa/cobertura.py`:

```
replanear(celdas_pendientes, cosechadas, k, desde, transitables) -> (orden, entradas, sin_alcance)
```

- Llama a `cobertura()` solo con las celdas en pie que faltan. El obstáculo y lo cosechado quedan fuera del lote,
  así que cada hueco nuevo recibe su anillo de cabecera.
- Llama a `secuencia_alcanzable` con lo cosechado como transitable.
- La cosechadora cambia su camino a partir de su índice actual. Si estaba a media pasada, la termina si sigue
  libre y luego toma el orden nuevo.

**Riesgo conocido:** una cabecera nueva alrededor de un obstáculo que aparece a media cosecha puede caer sobre
pasadas ya empezadas. Se acepta: se cosecha lo que haya en pie, aunque la cabecera quede incompleta (con
`k` = 2, el anillo ocupa 2 celdas).

## 5. Trace 2.6

Solo agrega cosas; un trace 2.5 sigue siendo válido. Cambia `formato.py` y el validador, así que **hay que
avisar a Unity antes** (acuerdo del 25 de noviembre: su `TraceLoader` se rompe si el formato cambia sin aviso).

| Qué | Formato |
|---|---|
| Estado nuevo | `DESCOMPUESTO` en `ESTADOS_COSECHADORA` y `ESTADOS_CARRO` |
| Evento `AVERIA` | `{agente, ticks, causa}`: `ticks` = duración prevista, `causa` = `"programada"` o `"aleatoria"` |
| Evento `REPARACION` | `{agente}` |
| Evento `OBSTACULO` | `{accion: "aparece" o "retira", celdas, causa, perdidas}`: `perdidas` = celdas en pie cuyo grano se pierde |
| Evento `RELEVO` | `{de, a, celdas}`: celdas pendientes que pasan de una cosechadora a otra |
| Mensaje nuevo | `FALLA` (performativa *failure*), con payload `{servicio, motivo}` |
| `config` del trace | Copia la sección `eventos`, para poder repetir la corrida |
| `mundo` | Sigue con los obstáculos iniciales; los nuevos solo llegan por eventos |

Lo que Unity tendría que agregar: el estado averiado (por ejemplo, máquina detenida con un ícono), el obstáculo
que aparece y desaparece, las celdas perdidas y la línea de relevo en el mapa.

## 6. Métricas

| Métrica | Qué mide | Sentido |
|---|---|---|
| `averias` | Cuántas hubo | neutro |
| `ticks_descompuesto` | Tiempo total con alguna máquina averiada | neutro |
| `ocio_por_averias` | Ticks de ocio de las cosechadoras mientras algún carro estaba averiado | menor |
| `recuperacion_promedio` | Ticks desde que un carro manda `FALLA` hasta la siguiente transferencia de esa cosechadora | menor |
| `servicios_fallidos` | Servicios que terminaron en `FALLA` | neutro |
| `grano_perdido` | Grano bajo obstáculos permanentes | menor |
| `celdas_relevadas` | Celdas que cosechó una cosechadora que no era la suya | neutro |

`porcentaje_entregado` se calcula sobre el grano cosechable, sin el perdido. Así 100 % sigue queriendo decir
«se entregó todo lo que se podía».

## 7. Fases

| Fase | Qué se hace | Termina cuando |
|---|---|---|
| **E0** | Datos: MTBF y tiempos de reparación de cosechadora y tractor con carro (ASABE EP496 y D497, extensión agrícola). Supuestos documentados | Hay tabla con fuente o «supuesto» en cada valor |
| **E1** | Config `eventos` y su validación; `mundo.aplicar_evento`; programador de eventos en `simulacion.ejecutar` (antes de que actúen los agentes); generadores aleatorios | A–G sin `eventos` dan lo mismo (`test_regresion.py`, `test_regresion_g.py`) |
| **E2** | Avería de carro: `DESCOMPUESTO`, mensaje `FALLA`, reintento inmediato, fallback de asignación directa; trace 2.6 parcial (`AVERIA`, `REPARACION`) | Pruebas de cada fila de la tabla 3.2 (carro); G real con una avería programada termina al 100 % y el trace es válido |
| **E3** | Avería de cosechadora sin relevo (espera a que la reparen) | Pruebas de la tabla 3.2 (cosechadora) |
| **E4** | `cobertura.replanear`, relevo y evento `RELEVO` | Una avería larga de cosechadora en G real termina antes con relevo que sin él; ninguna celda se cosecha dos veces ni se pisa cultivo |
| **E5** | Obstáculos nuevos (permanentes y temporales), grano perdido, cabecera dinámica; evento `OBSTACULO` | El caso del callejón: obstáculo nuevo a media pasada, 0 `vueltas_instantaneas` y 0 `pasos_sobre_cultivo` |
| **E6** | Métricas de la sección 6; experimento `g_real_robustez` (estrategias × nivel de averías × 20 seeds); reentrenar M1 con averías | Resultados en `docs/resultados_eventos.md` |
| **E7** | Unity: estado averiado, obstáculos dinámicos, relevo. Traces exportados | Lo acuerdan las sesiones de Unity y de Python; se exportan los traces con `tools/exportar_traces_unity.py` |

E2 y E5 no dependen entre sí: se pueden hacer en paralelo (por ejemplo, Oswaldo una y Joel la otra). E4 necesita
E3, y el relevo usa la misma `replanear` que E5: quien llegue primero la escribe.

## 8. Pruebas

- **Regresión:** sin `eventos`, A–G y G real idénticos (huella de ticks en `regresion_g.json`).
- **Una prueba por cada fila de las tablas de 3.2**, en mundos chicos (como `test_hileras.py`): estado antes,
  mensaje enviado, estado después, nadie se queda esperando.
- **Invariantes en G real con averías y obstáculos aleatorios, 20 seeds:** termina (no llega a `max_ticks`),
  100 % del grano cosechable entregado, trace válido, 0 colisiones, 0 pasos sobre cultivo, 0 vueltas
  instantáneas, ninguna celda cosechada dos veces.
- **Reproducibilidad:** misma seed y misma config dan la misma huella; cambiar `averias_aleatorias` no mueve los
  generadores de rendimiento, duración ni mensajes.

## 9. Riesgos

| Riesgo | Cómo se ataja |
|---|---|
| Esperas eternas (una cosechadora espera a un carro averiado) | `FALLA` explícito; y en la prueba de invariantes, ninguna corrida puede llegar a `max_ticks` |
| Un obstáculo encierra a una máquina o separa la bodega | Validación de conexión al cargar (programados); en aleatorios, se descarta el que desconecte |
| El relevo cosecha dos veces o deja celdas sin cosechar | Una sola fuente de verdad (`mundo._en_pie`) y la prueba de invariantes |
| Cambiar el trace rompe Unity | Avisar antes de E2; la versión 2.6 solo agrega cosas |
| Los resultados dependen de MTBF sin fuente | E0, y barrer el MTBF en el experimento |
| Choca con el bloqueo del horizonte (2+2 en campos grandes, ver la bitácora) | Un averiado es un agente quieto más: correr la prueba de invariantes también en campos generados grandes |

## 10. Decisiones abiertas

1. **¿Averías con tiempos de la literatura o supuestos?** Propuesta: E0 busca un día; lo que no aparezca se marca
   como supuesto y se barre.
2. **¿Desde cuánto se reparte la zona de una cosechadora averiada?** Propuesta: si la reparación termina después
   de que la otra acabe su zona, hay relevo; si no, se espera.
3. **¿Qué pasa si un obstáculo cae donde hay una máquina?** Propuesta: se pospone hasta que quede libre. La
   alternativa es forzar a la máquina a salir, pero complica la lógica y no aporta al estudio.
4. **¿Obstáculos aleatorios solo sobre rastrojo y camino, o también sobre cultivo?** Propuesta: rastrojo y camino
   para los aleatorios (no cambian el grano total ni el recorrido); cultivo solo en programados, para casos de
   prueba.
5. **¿El carro averiado conserva el grano o lo puede vaciar otro?** Propuesta: lo conserva (sin rescate en el
   nivel 1).
6. **¿Un tipo de máquina o los dos desde el principio?** Propuesta: carro primero (E2), porque es lo que más usa
   el despacho y lo más barato de hacer.
