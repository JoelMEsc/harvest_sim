# Especificación: terreno realista (forma real del campo, caminos y relieve)

> Contrato entre la simulación (Python) y la visualización (Unity) para simular y ver el cultivo real de **El Pueblito, Teocaltiche, Jalisco**.
> Todo lo de aquí es **opcional y está desactivado por defecto**: los escenarios A–F no cambian (`tests/test_regresion.py`).

## 1. Por qué entra por Python

Python es la única fuente de verdad y Unity solo reproduce el trace (especificación de la segunda entrega §14). Si Unity calculara las pasadas desde el KML, habría dos versiones de la cosecha: la que simula Python y la que dibuja Unity. Por eso:

1. el KML (trazado en Google Earth, en `harvest-simu-visualization/docs/cultivo/`) se convierte en Python en un **mapa de celdas** para la simulación;
2. la simulación corre sobre ese mapa;
3. el trace **2.3** lleva el mapa, la geometría real y el relieve;
4. Unity dibuja con eso, sin calcular nada.

## 2. Archivos

| Archivo | Qué es |
|---|---|
| `config/mapas/el_pueblito.kml` | Copia del KML de `docs/cultivo/harvestisim.kml` (la fuente) |
| `config/mapas/el_pueblito.convertidor.json` | Configuración del convertidor: tamaño de celda, tolerancias, ancho de camino y DEM (JSON, como los escenarios) |
| `config/mapas/el_pueblito.json` | Mapa generado (§5). **No se edita a mano** |
| `config/escenario_g.json` | Escenario G: agentes, capacidades y tasas, más `"mapa": "mapas/el_pueblito.json"` |
| `tools/kml_a_mapa.py` | Genera el mapa desde el KML (y desde el DEM, si se pide); `--figura` dibuja el mapa (`docs/figuras/terreno/el_pueblito_mapa.png`) |
| `src/harvest_sim/mapa/` | Lector del KML, proyección, soldadura de caminos, rasterizado y pasadas |

## 3. Convenciones del KML

Son las de `docs/cultivo/prompt_claude_code_cultivo.md` (Oswaldo). El nombre del *Placemark* se compara en minúsculas y sin acentos, y solo cuenta cómo empieza:

| Empieza con | Geometría | Significado |
|---|---|---|
| `cultivo`, `lote` | Polígono | Lote sembrado (se cosecha). `rumbo=45` en el nombre fija el rumbo de sus surcos |
| `camino`, `brecha` | Línea | Camino de terracería (transitable, no se cosecha) |
| `camino`, `brecha` | Polígono | Zona de camino |
| `obstaculo` | Polígono o punto | Obstáculo (arboleda, poste, construcción) |
| `surco`, `guia` | Línea | Guía del rumbo de los surcos del lote donde cae su punto medio |
| `bodega` | Punto | **Nuevo:** dónde se descarga el grano |
| `base` | Punto | **Nuevo:** dónde se estaciona una máquina (uno por punto) |
| `estacion`, `patio` | Polígono | **Estación de trabajo:** sus celdas son patio transitable y ahí van la bodega y las bases. También cuenta un polígono dentro de una carpeta que se llame así (como «Estacion de trabajo» en `campo_medio_circulo.kml`) |
| otro nombre | | Polígono → obstáculo; línea → camino |

Si el KML no trae `bodega` ni `base`, el convertidor los pone en un **patio** junto al camino más cercano a la entrada del lote más grande (§4.5).

Si trae una estación de trabajo, la bodega va en la celda de la estación que toca el camino y queda más cerca del campo, y las bases en las celdas de la estación que tocan el camino, de la más cercana a la bodega a la más lejana. Las demás celdas de la estación quedan como patio transitable (§4.5).

## 4. Conversión del KML al mapa

### 4.1 Proyección y orientación

- Las coordenadas geográficas pasan a **UTM 13N (EPSG:32613)** con `pyproj`, la misma proyección del DEM.
- La cuadrícula se gira con el **rumbo común de los surcos**: el promedio, ponderado por área, del rumbo de cada lote (guía `surco`, `rumbo=` en el nombre, o automático si no hay ninguno). El eje x de la cuadrícula sigue los surcos, así que **una fila de celdas es una pasada**.
- Las celdas son cuadradas, de `tamano_celda_m` (12 m por defecto: un cabezal maicero de 16 hileras a 76 cm).

### 4.2 Soldadura de caminos

Los caminos del KML se trazan a mano y en segmentos que no se tocan exactamente. Antes de rasterizar:

1. Un extremo de camino que queda a menos de `tolerancia_union_m` (5 m) de otro camino se une al punto más cercano de ese camino.
2. Un extremo que queda a esa distancia de un lote se une a su orilla: es una **entrada** del lote.
3. Cada unión se imprime y queda en el mapa (`soldaduras`): qué camino, con cuál y cuántos metros.
4. La red soldada debe ser **una sola pieza**. Si queda algo suelto, el convertidor falla y dice qué camino y a qué distancia: eso es un error de trazo y **se corrige en el KML**.

### 4.3 Tipos de celda

Cada celda es de un solo tipo, con esta prioridad:

| Prioridad | Tipo | Regla |
|---|---|---|
| 1 | `obstaculo` | Toca el obstáculo. Con celdas de 12 m, media celda ya da más que el margen de 3 m que deja la cosechadora |
| 2 | `camino` | Toca el camino (con su ancho), **salvo** que la celda sea mayoría lote y la línea central del camino no pase por el centro de la celda: un camino que corre por la orilla no se come el campo que apenas roza |
| 3 | `campo` | Al menos el 50 % del área de la celda cae en un lote |
| 4 | `patio` | Bodega y bases (§4.5) |
| 5 | `fuera_de_campo` | Todo lo demás |

Si, por respetar el campo de las orillas, los caminos en celdas quedan en varias piezas (aunque la red geométrica sea una), cada pieza se une a la principal por el **puente más corto de celdas de campo**. Esas celdas pasan a camino y el reporte dice cuántas son (17 en El Pueblito).

Cada celda de campo guarda su lote (A, B o C).

**Validaciones** (el convertidor falla si no se cumplen):
- el área cosechable difiere en menos de 5 % del área real: lotes menos obstáculos, porque el KML no tiene huecos y la arboleda está dentro del lote C. En El Pueblito la diferencia es de −2.6 %;
- todo el campo es alcanzable desde la bodega por camino, patio o campo;
- cada lote toca al menos una celda de camino.

### 4.4 Rumbo por lote

Sigue el algoritmo de `PasadasCultivo.cs` (portado a `mapa/pasadas.py`):
1. `rumbo=` manual;
2. si no, la guía `surco` que cae en el lote;
3. si no, el rumbo de 0 a 180° (en pasos de 0.5°) que da menos pasadas.

El rumbo se normaliza a 0–180°.

### 4.5 Patio de servicio

La bodega y las bases van en celdas que no son campo ni camino, pegadas al camino y lo más cerca posible del punto de la bodega. No pueden ir sobre un camino: si el camino es de una celda de ancho, una máquina estacionada lo taparía. Las celdas del patio son transitables para todos (la bodega sigue prohibida para la cosechadora, R9). Se generan `n_bases` bases (8 por defecto); el mundo asigna las primeras a los carros y las siguientes a las cosechadoras.

## 5. Formato del mapa (`config/mapas/*.json`)

```json
{
  "nombre": "el_pueblito",
  "fuente": {"kml": "el_pueblito.kml", "sha256": "…"},
  "tamano_celda_m": 12.0,
  "ancho": 80, "alto": 64,
  "bodega": [x, y],
  "bases": [[x, y], …],
  "obstaculos": [[x, y], …],
  "caminos": [[x, y], …],
  "fuera_de_campo": [[x, y], …],
  "lotes": {"A": [[x, y], …], "B": …, "C": …},
  "altura_m": [[…], …],
  "geo": {
    "epsg": 32613,
    "origen_utm": [E, N],
    "rumbo_grados": 52.4,
    "atribucion": "…",
    "formas": {
      "lotes": {"A": [[x_m, y_m], …], …},
      "obstaculos": [[[x_m, y_m], …], …],
      "caminos": [[[x_m, y_m], …], …]
    }
  },
  "soldaduras": [{"camino": "…", "con": "…", "metros": 3.9}, …]
}
```

- `altura_m` es opcional (§8).
- `geo.formas` está en **metros del marco de la cuadrícula**: el origen es la esquina de la celda (0, 0), x a lo largo de los surcos y y perpendicular.
- `geo.origen_utm` = (E0, N0) y `geo.rumbo_grados` = θ (desde el norte, en sentido horario) permiten volver a UTM. El eje x de la cuadrícula es la dirección de los surcos, (sin θ, cos θ) en (E, N). El eje y apunta a la **derecha** de los surcos, (cos θ, −sin θ):
  `E = E0 + x·sin θ + y·cos θ`, `N = N0 + x·cos θ − y·sin θ` (x e y en metros del marco de la cuadrícula).
  La y va a la derecha para que coincida con la convención de harvest_sim (norte = y − 1) y de Unity (la celda (x, y) se dibuja en (x·s, 0, −y·s)): así el mapa se ve como en la realidad y no en espejo.

## 6. Trace 2.3

Solo agrega campos a la versión 2.2. `TraceBuilder` escribe `"2.3"` **solo si el mundo tiene mapa**; A–F siguen escribiendo `"2.2"`, byte a byte igual que antes. El validador acepta 2.1, 2.2 y 2.3.

| Campo de `mundo` | Tipo | Qué es |
|---|---|---|
| `tamano_celda_m` | número > 0 | Metros por celda |
| `caminos` | lista de `[x, y]` | Celdas transitables que no se cosechan (caminos y patio) |
| `fuera_de_campo` | lista de `[x, y]` | Celdas que nadie pisa (fuera del predio) |
| `lotes` | `{nombre: [[x, y], …]}` | Celdas de campo de cada lote |
| `altura_m` | matriz alto × ancho | Altura de cada celda en metros (relieve) |
| `geo` | objeto | Como en el mapa (§5) |

- **Campo cosechable con 2.3:** todas las celdas menos obstáculos, `fuera_de_campo`, `caminos`, bodega y bases. Con 2.1 y 2.2 sigue la regla de siempre: filas y ≥ 1 sin obstáculos.
- En 2.3 los obstáculos pueden estar en cualquier fila; la fila 0 ya no es especial.
- La sección `config` del trace guarda `mapa` como `{"archivo", "sha256"}`, sin copiar el contenido (ya está en `mundo`).

## 7. Reglas nuevas

**R12. Nadie sale del predio.** Las celdas `fuera_de_campo` son fijas para todos, como los obstáculos (R10). Se aplica con `bloqueadas_fijas`.

**R13. No se pisa el cultivo en pie.** Solo aplica con mapa y con `politica.respetar_cultivo: true` (activado en G, `false` por defecto):

| Celda | Cosechadora | Carro |
|---|---|---|
| Camino o patio | Sí | Sí |
| Campo ya cosechado (rastrojo) | Sí | Sí |
| Campo sin cosechar | Solo cosechándolo, en el orden de su camino | **No** |
| Obstáculo o fuera de campo | No | No |
| Bodega | No (R9) | Sí |

- `mundo.bloqueadas_para(agent_id)` devuelve las celdas fijas más, para los carros, el campo sin cosechar. El conjunto en pie se actualiza con cada cosecha.
- El carro se estaciona junto a la cosechadora en rastrojo o camino. La celda de atrás en la pasada siempre está cosechada.
- Cuando la ruta de un carro se alarga por rodear el cultivo, se registra `RESTRICCION` con `regla: "R13_cultivo_en_pie"`, una por tramo.
- En traslado, la cosechadora prefiere caminos y rastrojo. Si no hay ruta así (un borde irregular del lote), cruza su propio cultivo en pie y se cuenta (`Cosechadora.cruces_cultivo`). En G pasa 23 ticks por corrida (~1.5 % de los ticks), en los cambios de pasada sobre bordes irregulares.
- Si un carro no tiene ruta, rechaza la llamada con `sin_ruta`.

## 8. Relieve

- `config/mapas/el_pueblito_dem.tif` es la ventana de El Pueblito (49 × 53 píxeles, 8 KB) del **Copernicus DEM GLO-30**. Se leyó del COG público `Copernicus_DSM_COG_10_N21_00_W103_00_DEM.tif` (AWS Open Data) y sirve para regenerar el mapa sin red.
- `mapa/relieve.py` lo remuestrea con interpolación **bilineal** (`rasterio.warp.reproject`) en el centro de cada celda, con una afín girada igual a la de la cuadrícula. El resultado va a `altura_m` del mapa y de `mundo`, y la atribución a `geo.atribucion`. Se activa con `"dem"` en el convertidor.
- **El Pueblito:** el campo va de 1705 a 1716 m. La pendiente media entre celdas vecinas es de 1.5 %, el percentil 95 de 5.2 % y la máxima de 16.6 %. El GLO-30 es un **modelo de superficie** (incluye árboles y construcciones), así que la arboleda aparece un poco más alta; se documenta.
- **Consumo por pendiente:** `combustible.factor_pendiente` (0 por defecto, sin efecto). Al subir de una celda a otra, el consumo por celda se multiplica por `1 + f · Δh / tamano_celda_m`; al bajar no se descuenta. La idea sale de ASABE D497 (resistencia por pendiente) y el valor de f es un supuesto documentado.
  - En G con f = 2, el combustible usado sube de 6144 a 6242 L (+1.6 %); el tiempo no cambia.
- **Unity** construye su terreno interpolando `altura_m`: no hace falta un heightmap aparte.

## 9. Zonas y orden de las pasadas (solo con mapa)

- **Zonas:** cada cosechadora recibe lotes completos, repartidos por número de celdas (el más grande a la que lleva menos). Si hay más cosechadoras que lotes, el lote más grande se parte en bandas de filas.
- **Orden dentro de un lote** (boustrophedon):
  - empieza en la fila de una orilla (la de y mínima o la de y máxima) y en el extremo más cercano a una celda de camino;
  - cada fila siguiente empieza en el extremo más cercano al final de la anterior;
  - los lotes de una cosechadora se recorren del más cercano a la bodega al más lejano.
- Sin mapa (A–F) sigue la serpentina de v0.1.

## 10. Unity

- Acepta 2.1, 2.2 y 2.3.
- Dibuja **en el marco de la cuadrícula**: x a lo largo de los surcos, sin rotar el mundo. `geo.rumbo_grados` solo orienta el norte y el sol.
- El terreno sale de `altura_m` (interpolado entre los centros de las celdas); las celdas, el maíz y las máquinas se apoyan en esa altura.
- Las mallas de lotes, caminos y obstáculos salen de `geo.formas`, con el código de mallas de `CultivoDesdeKML.cs`.
- Las celdas `fuera_de_campo` no llevan maíz.
- La atribución del DEM va en el HUD.

## 11. Pruebas mínimas

| Prueba | Verifica |
|---|---|
| Regresión A–F | Las mismas métricas que v0.1 y versión 2.2 |
| `test_mapa_area` | Área cosechable dentro del ±5 % del KML |
| `test_soldadura` | El KML actual queda en una sola red; un hueco de 20 m falla con nombre y distancia; con tolerancia 0 queda partido |
| `test_rumbo` | El rumbo de cada guía coincide con `PasadasCultivo.cs` |
| `test_validador_23` | 2.1, 2.2 y 2.3 validan; un 2.3 con un `camino` fuera del mapa falla |
| `test_bloqueadas_para` | Para el carro incluye el cultivo en pie y lo libera al cosecharse; la cosechadora no lo incluye; con `respetar_cultivo: false` nada cambia |
| Integración G | Termina con 4 estrategias × 20 seeds, 0 colisiones, nadie en `fuera_de_campo` (R12) y ningún carro sobre cultivo en pie (R13) |
| Relieve | Las alturas coinciden con el DEM en puntos de control; con factor 0 el consumo es igual |

## 12. Escenario G (El Pueblito)

`config/escenario_g.json`: 2 cosechadoras y 2 carros sobre `mapas/el_pueblito.json`, con `politica.respetar_cultivo: true`. El ancho, el alto y los obstáculos vienen del mapa. Las unidades siguen siendo las del simulador (celdas, ticks y unidades de grano), pero los valores se derivaron de datos reales para que las proporciones sean realistas:

| Parámetro | Valor | Cómo se obtuvo |
|---|---|---|
| Celda | 12 m | Cabezal maicero de 16 hileras a 76 cm |
| 1 unidad de grano | una celda de 12 × 12 m ≈ 65 kg | Maíz de temporal en Los Altos de Jalisco, ~4.5 t/ha (supuesto; SIAP reporta 3–6 t/ha en la región) |
| 1 tick | ~7 s | Lo que tarda la cosechadora en avanzar una celda de 12 m a ~6 km/h |
| `capacidad_cosechadora` | 120 | Tolva de ~8 t (cosechadora de tamaño medio; la S7 700 lleva 10.6 m³) |
| `capacidad_carro` | 360 | Tres tolvas (~23 t; un Kinze 1121 lleva ~28 t) |
| `tasa_transferencia` | 12 por tick | Sinfín de descarga de ~150 L/s (~0.11 t/s ≈ 0.8 t por tick) |
| `tasa_descarga` | 24 por tick | Carro de 550 bu/min (~14 t/min ≈ 1.6 t por tick) |

**Zonas:** la cosechadora 1 lleva el lote C (919 celdas) y la 2 los lotes A y B (853).

**Corridas:** ver §13 (las 4 estrategias, unos 20 s por corrida).

En el trace, `config.mapa` queda como `{"archivo", "sha256"}`: el mapa completo ya va en `mundo`. A–F no cambian sus métricas, aunque `config.politica` ahora incluye `respetar_cultivo: false`.

## 13. Resultados de P5: agentes en el campo real

`tools/verificar_terreno.py` corre G con las 4 estrategias × 20 seeds y revisa las reglas **desde el trace**:

| Estrategia | Ticks | Ocio total | Colisiones | BLOQUEO | R12 | Carros sobre cultivo (R13) | Cosechadora sobre cultivo sin cosechar |
|---|---|---|---|---|---|---|---|
| base | 1692 | 806 | 0 | 0 | 0 | 0 | 23 ticks |
| subasta | 1701 | 797 | 0 | 0 | 0 | 0 | 23 ticks |
| anticipada | 1481 | 390 | 0 | 0 | 0 | 0 | 23 ticks |
| anticipada_plus | 1463 | 360 | 0 | 0 | 0 | 0 | 23 ticks |

- Las 80 corridas terminan y validan, y entregan el 100 % del grano. Tardan ~21 s cada una.
- G no tiene incertidumbre, así que las 20 seeds dan lo mismo.
- En el campo real, el **despacho anticipado baja el ocio un 52 %** (55 % con anticipada_plus): los traslados son largos y el carro necesita salir antes.
- **R13 casi nunca alarga una ruta en las corridas** (1 restricción por corrida en anticipada_plus): la cosecha avanza desde la entrada, así que el rastrojo une siempre los caminos con la cosechadora. Además, en la cuadrícula rodear por un camino en escalera mide lo mismo que cruzar (vecindad 4); R13 solo alarga las rutas que tienen que retroceder. La prueba `test_r13_se_registra_cuando_el_carro_rodea_el_cultivo` construye ese caso: llegar al camino (12, 23) sin pisar maíz cuesta 106 celdas más, y se registra la `RESTRICCION`.

Los experimentos de P7 (estrategias, factor de pendiente y G con y sin R13, con la compactación del suelo) están en `docs/resultados_terreno.md`.

## 14. Trace 2.4: hileras (plan de hileras y rutas)

Con `politica.movimiento = "hileras"` el trace es **2.4**. Agrega a 2.3:

| Campo | Contenido |
|---|---|
| `mundo.cabecera` | Celdas de cabecera: los extremos de las hileras (k = ceil(2R/s) celdas) y las orillas. Se cosechan primero. |
| `mundo.pasadas` | Tramos de fila `[x0, y, x1]` a lo largo de las hileras. Cabecera + pasadas cubren el campo sin repetir. |
| Evento `TRAYECTORIA` | Una vuelta de cabecera: `agente`, `tramo` (`vuelta`), `puntos` `[x, y, rumbo]` en metros del marco de la cuadrícula (la celda (c, f) está en (c·s, f·s); rumbo en radianes, 0 = +x) y `ticks` que dura. Es la curva de Dubins con el radio de giro; solo se emite en las vueltas de fin de pasada a una pasada cercana. |
| `config.maquinas` | Radio de giro y velocidades de la cosechadora y del carro (supuestos documentados). |
| Estado del carro `RECIBIENDO_EN_MARCHA` | H6 (`politica.descarga_en_marcha`): va al lado de la cosechadora, a su altura y en la fila vecina, y recibe grano mientras ella sigue cosechando. Métricas `grano_en_marcha`, `descargas_en_marcha` y `ticks_en_marcha`. |
| `RESTRICCION R14_hileras` | La cosechadora iba a entrar de lado a una pasada y entró de frente desde la cabecera. |

- **Métricas** (con mapa): `entradas_de_lado` (cuenta solo fuera de la cabecera), `pasos_sobre_cultivo`, `vueltas_instantaneas` y `eficiencia_campo`. Con hileras las tres primeras son 0 en G.
- **Visor 2D:** muestra la cabecera en pie con otro color.
- **Unity:** lee 2.4 desde H7.

## 15. Trace 2.5: G realista (máquinas reales y tiempo real)

Plan: `docs/planes/plan_g_realista.md`; resultados: `docs/resultados_g_real.md`. Solo agrega campos a la 2.4 y se escribe cuando el escenario trae la sección `real` (`config/escenario_g_real.json`); A–G no cambian.

| Campo | Significado |
|---|---|
| `mundo.segundos_por_tick` | Duración de un tick en segundos (1.44 en G realista); obligatorio en 2.5 |
| `mundo.unidad_grano` | `"kg"`: cargas, capacidades, tasas y rendimiento en kg; obligatorio en 2.5 |
| `config.real` | La sección resuelta: ticks por celda por máquina y estado, litros por hora, tanques, rendimiento, las fichas con el origen de cada dato y las fuentes citadas |

**Reglas:**
- **Movimiento:** cada máquina tarda k ticks en cruzar una celda según su estado (`config.real.ticks_por_celda`): cosechadora 5 cosechando, 3 en traslado y 6 en la vuelta; carro 2 vacío y 3 cargado.
- **R15:** ningún agente cambia de celda antes de pasar el menor k de su tipo. Se revisa desde el trace con `tools/verificar_terreno.py`.
- **`real` exige `politica.movimiento = "hileras"`.**

**Métricas** (solo en 2.5): `tiempo_completacion_h`, `tiempo_ocioso_total_h`, `toneladas_entregadas`, `hectareas`, `ha_por_hora`, `ha_por_hora_por_cosechadora`, `litros_por_ha` y `litros_por_tonelada`. `eficiencia_campo` se multiplica por k de cosecha.

**Unity** interpola el cruce de cada celda durante sus k ticks (`CellSpans`) y muestra el reloj real y las cargas en toneladas.

## 16. Costos y recomendación de flota (RF)

Plan: `docs/planes/plan_finanzas_flota.md`; resultados: `docs/resultados_finanzas.md`. Nada de esto cambia A–G ni G realista: el campo generado es una sección nueva, y el dinero se calcula fuera de la simulación, desde el trace.

**Campo generado** (`campo` en lugar de `mapa`, solo con `real`):
- `{"campo": {"largo_m": 1000, "ancho_m": 1000}}`. `mapa/rectangulo.mapa_rectangular` arma en memoria un mapa con el formato del §5:
  - un lote «A», con las hileras a lo largo del lado largo;
  - un camino perimetral;
  - un patio en la fila 0, con la bodega y 8 bases.
- El lado más corto mide al menos 60 m (5 pasadas).
- Con `real`, las zonas de las cosechadoras son bandas con el mismo número de celdas (±1 fila).

**Ficha de precios** (`config/precios/*.json`, `tipo: "precios"`): cada dato es `{"valor", "fuente" | "supuesto"}`, como en las fichas de máquinas. `unidades` reconoce `MXN`, `día` y `%`. `fichas.cargar_precios` devuelve:

| Clave | Unidad | Significado |
|---|---|---|
| `tarifa_cosecha_ha` | MXN/ha | Maquila de cosecha |
| `proporcion_carro` | — | Costo del carro / costo de la cosechadora |
| `renta_cosechadora_dia`, `renta_carro_dia` | MXN por jornada | Renta con operador |
| `renta_incluye_diesel` | sí/no | Si no, el diésel de la corrida se cobra a `precio_diesel_l` |
| `precio_diesel_l`, `precio_maiz_t` | MXN/L, MXN/t | |
| `perdida_por_dia` | fracción por día | Grano que se pierde por cada día que espera en el campo |
| `jornada_h` | h | Horas de cosecha por día |
| `costo_produccion_ha` | MXN/ha | Para la utilidad del ciclo; igual con cualquier flota |
| `limite_ha`, `area_por_defecto_ha` | ha | Tamaño máximo (Ley Agraria) y el de ejemplo |

**Economía de una corrida** (`datos.finanzas.economia(trace, precios, modo)`; exige `mundo.segundos_por_tick`):
- **Días:** `ceil(horas / jornada)`. El tick t cae en el día `floor(t · dt / (jornada · 3600))`.
- **Renta, según el modo de cobro:**
  - `"hora"` (por defecto): n · horas / jornada · renta;
  - `"dia"`: n · días · renta;
  - `"ha"`: tarifa · ha, y la proporción del carro sobre eso.
- **Pérdida por retraso:** Σ_d toneladas cosechadas el día d × p × d; el día 0 no pierde.
- **Valor de la cosecha:** toneladas entregadas × precio.
- **Ganancia de la cosecha:** valor − renta − diésel − pérdidas.
- **Utilidad del ciclo:** ganancia − costo de producción × ha.
- **Además:** costo y ganancia por ha y por t, margen, punto de equilibrio (t/ha), toneladas por día y ocio por máquina.

**Recomendación** (`datos.flota.recomendar(largo, ancho, precios, ..., plazo_dias=None)`):
1. Estima todas las flotas hasta `max_cosechadoras` × `max_carros`.
   - Ritmo de una cosechadora: rendimiento × ancho × velocidad × 0.76 × (1 − 0.04 por cada cosechadora extra).
   - Ritmo de un carro: capacidad / ciclo × 0.39.
   - El sistema va al ritmo del más lento.
2. **Candidatas:** la mejor estimada que cabe en el plazo y sus vecinas, hasta `max_candidatas`.
3. Simula cada candidata con `anticipada_plus` y `seeds` seeds; el pool de procesos usa `spawn`.
4. **Ranking** por ganancia media.
   - Diferencias pareadas por seed contra la mejor, con IC 95 % (`significativa` si su límite inferior es > 0).
   - Si una más barata no es significativamente peor, se recomienda la más barata (`empate`).
5. **Plazo:** una flota que pasa de `plazo_dias` jornadas en alguna seed va a `fuera_de_plazo`. Si ninguna alcanza, `recomendada` es `null`.
6. **Sensibilidad:** cada precio de `PRECIOS_SENSIBLES` × 0.8 y × 1.2, sobre los mismos traces.

**Servidor** (§14 de la segunda entrega, más estas rutas):

| Ruta | Entrada | Salida |
|---|---|---|
| `POST /api/simulaciones` | `{"campo", "cosechadoras", "carros", "seed", "estrategia"}` | El trace (2.5) |
| `POST /api/economia` | El mismo cuerpo, más `modo` | `economia(...)` de esa corrida (de la caché) |
| `GET /api/campos/limites` | — | Lado mínimo, ha máximas y por defecto, flota y plazo máximos, jornada, modos de cobro |
| `POST /api/recomendaciones` | `{"campo", "plazo_dias", "max_cosechadoras", "max_carros", "seeds", "max_candidatas", "modo"}` | 202 con `id` y `estado: "en_fila"` |
| `GET /api/recomendaciones/{id}` | — | `estado` (`en_fila`, `corriendo`, `terminada`, `error`), `avance {hechas, total}`, `lugar_en_fila`, `resultado`, `error` |
| `GET /dashboard/{id}` | — | Página de la recomendación; mientras corre, una página de espera (202) que se recarga sola |
| `GET /dashboard/simulacion` | `largo_m`, `ancho_m`, `cosechadoras`, `carros`, `seed`, `modo` | Página económica de esa corrida |

Las recomendaciones corren de una en una, en orden de llegada, y viven en memoria.

**Unity** (harvest-simu-visualization #15): el panel «Campo nuevo» solo arma y muestra (`FieldRequests`, `FieldPanel`):
- valida contra `/api/campos/limites`;
- simula, pide la recomendación con su avance, reproduce la recomendada y abre el dashboard con `Application.OpenURL`.
