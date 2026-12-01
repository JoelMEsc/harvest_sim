# Lo que se hizo en tu parte, explicado fácil

Esto es para ti, para que entiendas qué se hizo y lo puedas explicar en la revisión. Empieza de cero y sin palabras raras; las palabras técnicas vienen en el glosario del final.

---

## 1. Recordatorio: de qué va el proyecto

Es una simulación de un campo en una cuadrícula, como un tablero de ajedrez:

- Las **cosechadoras** recorren el campo cosechando grano.
- Cuando se llenan, un **carro** va por el grano, se lo pasa a su tolva, lo lleva a la **bodega** (la esquina de arriba a la izquierda) y regresa a su base.
- Todo avanza por **ticks**: en cada tick, cada agente hace una sola cosa (moverse una celda, esperar, descargar…).

En la **primera entrega** había 1 cosechadora y 1 carro, y el carro solo salía cuando la cosechadora ya estaba llena.

En la **segunda entrega** (la de ahora) hay **varias cosechadoras y varios carros**, con **obstáculos** (muros). Tu parte es:

1. **Que los carros no choquen ni se atoren** (las rutas).
2. **Que el carro participe en una "subasta"** para decidir qué carro atiende a qué cosechadora.

---

## 2. Tu parte en una frase

> Hiciste que los carros planeen su camino **pensando en el tiempo** (no solo en el espacio) para no chocar, y que **compitan con ofertas** por cada trabajo.

---

## 3. Parte 1: las rutas (`rutas.py`)

### El problema

Imagina un pasillo de una sola celda de ancho, con un carro de cada lado:

```
  Carro A →   [ ][ ][ ][ ][ ]   ← Carro B
```

Con lo que había antes, cada carro decía "si la celda de enfrente está ocupada, busco otro camino". En un pasillo **no hay otro camino**, así que los dos se quedan parados viéndose para siempre. A eso se le llama **bloqueo**.

### La solución: apartar celdas por tiempo ("reservas")

Es como **reservar mesa en un restaurante**: cada carro avisa de antemano

> "En el tick 5 voy a estar en esta celda, en el tick 6 en esta otra…"

y los demás carros **planean su camino respetando esas reservas**. Si el carro B ve que el A ya reservó el pasillo para los ticks 3 a 6, B decide **esperar** a un lado y pasar después. Nadie choca y nadie se atora.

### Las funciones que se agregaron a `rutas.py`

| Función | Qué hace, en fácil |
|---|---|
| `bfs_tiempo` | **La importante.** Busca el camino más rápido de A a B sin pisar las celdas que otros ya apartaron en ese momento. En cada tick puede moverse o **esperar**. |
| `reservas_de_ruta` | Convierte un camino en la lista de "celda + tick" que el carro aparta. |
| `estimar_costo` | Calcula **cuántos ticks tardaría** un carro en llegar junto a una cosechadora. Ese número es su oferta en la subasta (ver la parte 2). |
| `distancias` | Calcula cuántos pasos hay desde una celda a todas las demás. Es una ayuda para las otras funciones. |
| `clasificar_desvio` | Si el carro tuvo que dar una vuelta, dice **por qué**: un muro, otro carro, o para no cruzarse con alguien. Sirve para dejarlo registrado en el log. |

Las 4 funciones que hiciste en la primera entrega (`vecinos`, `bfs`, `elegir_celda_objetivo`, `siguiente_paso`) **no se tocaron**.

### Cómo funciona `bfs_tiempo` por dentro

Tu `bfs` normal pensaba en **lugares**: "¿a qué celdas puedo llegar?".

`bfs_tiempo` piensa en **lugar + momento**: "¿puedo estar en la celda (3,2) en el tick 7?".

En cada paso tiene 5 opciones, siempre en este orden: **esperar, Norte, Este, Sur, Oeste**. Descarta una opción si:

1. Se sale del mapa o es un muro.
2. Otro carro ya apartó esa celda en ese tick.
3. Haría que dos carros se **crucen de frente** (A va a donde está B mientras B va a donde está A). Eso también es choque.

Solo toma en cuenta las reservas de los próximos **10 ticks** (eso se llama "horizonte"). Más adelante el futuro cambia, así que no vale la pena planearlo con detalle; además, cada carro vuelve a planear en cada tick.

### ¿Esperar cuenta como bloqueo?

**No.** Si el carro decidió esperar porque así lo planeó, es parte del plan. Un **bloqueo** es solo cuando el carro no tiene **ninguna** forma de avanzar. En los escenarios del proyecto eso no debe pasar nunca.

---

## 4. Parte 2: el carro en la subasta (`carro.py`)

### La idea

Antes, cada cosechadora tenía un carro fijo. Ahora, cuando una cosechadora necesita carro, **pregunta a todos los carros** y se queda con el que llegue más rápido. Es como pedir un Uber: varios choferes ofrecen, gana el que llega antes.

### Los mensajes, paso a paso

```
  Cosechadora                                Carro
      │                                        │
      │ ── "¿Quién viene por mí?" ───────────► │  (SOLICITUD_SERVICIO)
      │                                        │  El carro calcula cuánto tardaría
      │ ◄── "Yo, llego en 12 ticks" ────────── │  (PROPUESTA)
      │     o "No puedo"  ──────────────────── │  (RECHAZO: no le cabe o no tiene gasolina)
      │                                        │
      │ ── "Ganaste, ven" ───────────────────► │  (ACEPTACION)
      │     o "Gracias, ganó otro" ──────────► │  (RECHAZO_PROPUESTA)
      │                                        │
      │         ... el carro llega y espera junto a ella ...
      │                                        │
      │ ── "Ya te pasé el grano" ────────────► │  (TRANSFERENCIA_TERMINADA)
```

**Tú hiciste el lado del carro** (la columna de la derecha). El lado de la cosechadora es de Emilio.

### ¿Cómo calcula el carro su oferta?

Suma:

1. **Lo que le falta de los trabajos que ya tiene apuntados** (ir, recibir el grano, ir a la bodega, descargar…).
2. **Lo que tarda en llegar** junto a la nueva cosechadora desde donde va a quedar.

Ejemplo: si ya tiene un trabajo que le toma 9 ticks y luego necesita 3 pasos para llegar, su oferta es **12**.

### Lo que hace el carro con sus trabajos

- **Fila de trabajos:** los atiende en el orden en que los ganó.
- **Acompañar:** con el "despacho anticipado", la cosechadora pide carro **antes de llenarse** y sigue cosechando. El carro la **sigue** y se pone a su lado sin estorbarle el camino.
- **Encadenar** (opción `encadenar_servicios`): si después de una cosechadora todavía tiene espacio, va por la siguiente **antes** de ir a la bodega.
- **Atender desde la bodega** (opción `atender_desde_bodega`): después de descargar, va directo al siguiente trabajo sin regresar a su base.
- **Gasolina:** antes de aceptar o salir revisa que le alcance para ir, trabajar y volver sin bajar de la reserva. Si no le alcanza, rechaza o se queda en su base a recargar.

### Lo que NO cambió (muy importante)

Con la configuración de siempre (1 carro, modo `"directa"`), el carro hace **exactamente lo mismo que en la primera entrega**. Se comprobó corriendo los escenarios A, B y C: el resultado es **idéntico byte por byte**. Así las mejoras se pueden comparar contra lo de antes.

---

## 5. Los problemas que salieron y cómo se arreglaron

Para probarlo se hizo una **prueba de estrés**: 1128 simulaciones con mapas al azar, muros, 2 o 3 carros y las 4 estrategias. Ahí salieron casos en los que **dos carros se quedaban esperándose para siempre**. No chocaban, pero tampoco avanzaban. Cada uno se arregló con una regla:

| Problema (en fácil) | Regla que lo arregla |
|---|---|
| Un carro iba a meterse a una celda donde había otro que no había apartado nada | **Nunca entrar a una celda ocupada en este momento**, aunque nadie la haya reservado |
| Un carro decía "me muevo en el siguiente tick" y al siguiente tick volvía a decir lo mismo, para siempre, mientras otro lo esperaba | **Cumplir lo prometido:** si su plan anterior sigue sirviendo, lo cumple; solo lo cambia por uno que llegue **más rápido** |
| Un carro "le robaba" la bodega a otro aprovechando que su reserva terminaba un tick antes | **Reservar un tick de más** |
| Un carro trataba la bodega como su estacionamiento y nadie más podía planear usarla | En la bodega **solo aparta el tiempo que tarda en descargar**, y aparta también **por dónde va a salir** |
| Un carro planeaba "pasar a través" de otro carro estacionado | **Los que están quietos se quedan:** se asume que un carro estacionado no se va a mover |
| Dos carros de frente en un pasillo, o uno esperando justo en la salida de la bodega | **Pedir y ceder el paso:** el que está atorado le pide al otro que se haga a un lado, y el otro se aparta. Si los dos se piden al mismo tiempo, gana el de número menor (`carro_1` antes que `carro_2`) |

### El resultado

| | Simulaciones | Terminaron bien | Choques |
|---|---|---|---|
| Con 2 carros | 608 | **608 (todas)** | **0** |
| Con 3 carros | 520 | 470 | **0** |

**Nunca hubo un choque.** Con 3 carros todavía hay un caso raro en la bodega que no se arregló, pero **los escenarios del proyecto usan como máximo 2 carros**, así que no afecta. Quedó anotado como "limitación conocida".

---

## 6. Qué archivos se tocaron

| Archivo | Qué tiene |
|---|---|
| `src/harvest_sim/rutas.py` | Las funciones nuevas de rutas |
| `src/harvest_sim/carro.py` | El carro con la subasta |
| `tests/test_rutas.py` | 10 pruebas nuevas de rutas |
| `tests/test_carro.py` | 8 pruebas nuevas del carro (incluida la del pasillo con 2 carros) |
| `docs/equipo/oswaldo/rutas.md` y `carro.md` | Tus notas técnicas (más detalladas que este archivo) |
| `docs/decisiones.md` | Una entrada con las decisiones que se tomaron |

Todo está en tu rama `branch-oswaldo-rutas`, en 2 commits, y ya está subido a GitHub. **Falta abrir el PR** a `development`.

---

## 7. Lo que tienes que avisarle a tus compañeros

- **Carlos (el mundo):** tu carro usa funciones del mundo que él tiene que hacer: `reservar`, `reservas`, `posicion`, `estado_de` y las de gasolina. Cuando un carro aparta celdas nuevas, `reservar` tiene que **reemplazar** las que ya tenía desde ese tick en adelante.
- **Emilio (la cosechadora):** la cosechadora también va a usar `bfs_tiempo`. Tiene que llamarla con **el tick anterior** (`t - 1`) y apartar su celda cuando esté quieta, para que los carros no planeen pasar por encima de ella.
- **Ilan (pruebas):** la prueba del pasillo ya existe con datos falsos; él hará la de verdad con el escenario E.

Mientras Carlos y Emilio no suban su parte, tu carro se probó con un **mundo falso** (una copia simplificada dentro de las pruebas). La prueba final con el escenario E real queda pendiente de ellos.

---

## 8. Cómo correr las pruebas tú mismo

En la terminal, dentro de la carpeta del proyecto:

```
.venv\Scripts\python.exe -m pytest tests/test_rutas.py tests/test_carro.py -q
```

Debe salir **34 passed**. Si corres todas las pruebas (`-m pytest -q`), fallan 3 que **no son tuyas**: son de Windows y ya fallaban antes.

---

## 9. Preguntas que te pueden hacer en la revisión (con respuesta corta)

**¿Por qué no chocan los carros?**
Porque cada uno aparta de antemano en qué celda va a estar en cada tick, y los demás planean respetando eso. Además, nunca entran a una celda ocupada en ese momento.

**¿Por qué subasta y no "mandar el carro más cercano"?**
Porque cada carro sabe cosas que solo él conoce: cuánto trabajo tiene pendiente y cuánta gasolina le queda. La subasta deja que cada uno decida con esa información. Además, es un protocolo de comunicación entre agentes (Contract Net), que es tema del curso.

**¿Qué es el horizonte?**
Cuántos ticks hacia adelante se toman en cuenta las reservas: 10. Más allá no tiene caso, porque los carros vuelven a planear en cada tick.

**¿Esperar es un bloqueo?**
No. Si el carro decidió esperar, es parte de su plan. Bloqueo es cuando no tiene ninguna forma de avanzar.

**¿Por qué BFS y no A\*?**
Porque todos los pasos cuestan lo mismo (1 tick). En ese caso BFS ya encuentra el camino más rápido, y es más simple.

**¿Por qué con la configuración de siempre da lo mismo que antes?**
Para poder comparar: cada mejora se mide contra la línea base de la primera entrega, con los mismos números.

**¿Qué pasa con 3 carros?**
Nunca chocan, pero en un caso raro en la bodega pueden quedarse esperando. Los escenarios usan como máximo 2 carros, y está documentado.

---

## 10. Glosario

| Palabra | Qué significa |
|---|---|
| **Tick** | Un turno de la simulación |
| **Celda** | Un cuadrito del mapa, con coordenadas (x, y) |
| **BFS** | Forma de buscar el camino más corto revisando primero lo que está a 1 paso, luego a 2, etc. |
| **Reserva** | "Aparto esta celda en este tick" |
| **Horizonte** | Cuántos ticks hacia adelante cuentan las reservas (10) |
| **Intercambio** | Dos carros que se cruzan de frente en el mismo tick (cuenta como choque) |
| **Bloqueo** | Un carro que quiere moverse y no tiene ninguna forma de hacerlo |
| **Subasta / Contract Net** | Los carros ofrecen y gana el que llega más rápido |
| **Despacho anticipado** | La cosechadora pide carro antes de llenarse (por ejemplo, al 70 %) |
| **Línea base** | Cómo funcionaba en la primera entrega; contra eso se compara todo |
| **Modo `directa`** | El modo de la primera entrega (cada cosechadora tiene su carro fijo) |
| **Modo `subasta`** | El modo nuevo (los carros compiten por cada trabajo) |
| **Restricción** | Un aviso en el log de que una regla de seguridad cambió lo que hizo un agente |
| **Doble de prueba / mundo falso** | Una versión simplificada del mundo para probar el carro sin esperar a los demás |
