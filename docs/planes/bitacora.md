# Progreso: terreno realista (bitácora para no perder el hilo)

> **Bitácora del trabajo con Claude Code** (terreno, M1 e hileras), versionada el 27 de noviembre de 2026. Las menciones al «scratchpad» eran carpetas temporales de trabajo que ya no existen; todo lo necesario para continuar está en el repo (ver `docs/estado_y_pendientes.md`).

> Documento personal, fuera de los repos. El plan está en `tc2008b/plan_terreno_realista.md`. Este archivo dice **qué está hecho, qué sigue y cómo retomarlo**. Se actualiza al terminar cada paso.

## Cómo retomar (si se cortó la sesión)

1. Leer este archivo completo y el plan.
2. `cd tc2008b/harvest_sim && git status -sb && git log --oneline -5`: la rama de trabajo es `branch-joel`.
3. Unity: el clon está en `tc2008b/harvest-simu-visualization` y la rama de trabajo es `terreno-2.3` (sale de `origin/dev`).
4. Seguir con el primer paso que no tenga ✅ en la tabla de abajo.
5. Probar con:
   ```
   SDL_VIDEODRIVER=dummy MPLBACKEND=Agg .venv/bin/python -m pytest -q -p no:cacheprovider
   ```
   Correr también `tools/` si aplica.

## Ramas y reglas

- **harvest_sim:** todo va en `branch-joel` (sale de `origin/development`). Un commit por paso, con el mensaje en español y la línea `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Nunca un commit directo a `development` ni a `main`.
- **Unity:** la rama `terreno-2.3` en `GioMax102/harvest-simu-visualization`, con PR a `dev`.
- **Push, PR y merge:** según lo que Joel diga (ver «Permisos»).
- **Regresión:** A–F deben dar siempre las métricas de v0.1 (`tests/test_regresion.py`). Toda novedad queda desactivada por defecto.

## Permisos (respuesta de Joel)

- Descargar la ventana del DEM e instalar shapely, pyproj y rasterio: **autorizado** (2026-11-25).
- Push y PR: **todo a `branch-joel`**. Yo reviso el CI y **hago el merge de mis propios PR** (`branch-joel` → `development`) cuando está en verde, uno por fase. En Unity: `terreno-2.3` → `dev`, verificado con las pruebas locales de Unity (no hay CI ahí).

## Decisiones finas tomadas al implementar (no están en el plan)

1. **No hay camión en harvest_sim:** el carro lleva el grano a la bodega. Por eso R13 aplica a los carros.
2. **El trace es 2.3 solo si el mundo tiene mapa.** `TraceBuilder` escribe `"2.3"` cuando `mundo` trae algún campo de 2.3; si no, escribe `"2.2"` como hoy. Así A–F no cambian (ni sus bytes) y Unity sigue leyendo A–F mientras se adapta.
3. **Caminos en la cuadrícula:** se rasterizan con la línea central de cada camino, usando todas las celdas que toca la línea (supercover). Así la red queda conectada en vecindad 4 aunque el camino sea de 4 m y la celda de 12 m. Una celda de camino gana sobre campo solo si la línea pasa por ella; el área perdida se mide contra el ±5 % de C1.
4. **Patio de servicio:** la bodega y las bases van en celdas que no son campo ni camino, junto al camino y cerca del punto de la bodega. Si fueran sobre un camino de una celda, las máquinas estacionadas lo taparían. En el trace 2.3 las celdas del patio van en `caminos` (transitables).
5. **Zonas por lote:** cada cosechadora recibe lotes completos, repartidos por tamaño (el más grande primero, a la cosechadora con menos celdas). Si hay más cosechadoras que lotes, el lote más grande se parte en bandas de filas. Las filas de la cuadrícula siguen el rumbo de los surcos: **una fila es una pasada**.
6. **Orden de las pasadas en un lote:**
   - empieza en la fila de la orilla (la de mínima o la de máxima y) y en el extremo más cercano a una celda de camino (BFS desde la bodega por caminos);
   - cada fila siguiente empieza en el extremo más cercano al final de la anterior (boustrophedon).

   Solo aplica con mapa; en A–F sigue la serpentina de v0.1.
7. **R13:**
   - es estricta para los carros;
   - la cosechadora en traslado prefiere caminos y rastrojo; si no hay ruta, cruza su propio cultivo en pie (se cuenta y la prueba exige que pase poco o nada en G);
   - `mundo.bloqueadas_para(agent_id)` = fijas (R9, R10, R12) + cultivo en pie para los carros;
   - el conjunto en pie se mantiene de forma incremental (cada cosecha libera una celda).
8. **Unity dibuja en el marco de la cuadrícula** (sin rotar). `geo.formas` viene en metros de la cuadrícula y el heightmap se remuestrea en Python en ese mismo marco. `geo.rumbo_grados` solo sirve para el norte y el sol.
9. **El mapa en el trace:** `config.mapa` lleva el contenido cargado; en el trace, la sección `config` solo guarda `{"archivo", "sha256"}` para no duplicar el mapa (que ya va en `mundo`).
10. **Rutas relativas del mapa:** `cargar_config` busca `mapa` junto al JSON y, si no está, en `config/` del repo. Así funcionan los experimentos y el servidor, que escriben la configuración en un directorio temporal.

## Pasos (marcar ✅ y anotar el commit al terminar)

| Paso | Qué | Dónde | Estado | Commit |
|---|---|---|---|---|
| P0 | `docs/especificacion_terreno.md` y la decisión «la forma entra por Python» | harvest_sim | ✅ | e820308 (PR #20, merge) |
| P1 | Formato 2.3: `formato.py`, validador, `campo.py`, versión condicional en `trace.py`, ejemplo 2.3 (`tools/traces_ejemplo_23.py`, `tests/fixtures/trace_ejemplo_23.json`) y pruebas | harvest_sim | ✅ | 9a932d2 (PR #20, merge) |
| P2 | `src/harvest_sim/mapa/` (KML, proyección, soldadura, rasterizado, patio, pasadas portadas), `tools/kml_a_mapa.py`, `config/mapas/el_pueblito.{yaml,json}`, `config/escenario_g.json` y pruebas | harvest_sim | ✅ | 5a69a79 (PR #21, merge) |
| P3 | Config con `mapa`; mundo con tipos de celda, patio, R12, `bloqueadas_para` (R13), zonas por lote y orden de pasadas; alcanzabilidad; `descripcion()` 2.3 | harvest_sim | ✅ | PR #22 (merge) |
| P4 | `tools/dem_a_alturas.py`, `altura_m` en el mapa y en el mundo, factor de pendiente y pruebas | harvest_sim | ✅ | PR #24 (merge) |
| P5 | Carro y cosechadora con `bloqueadas_para` y R13; correr G con 4 estrategias × 20 seeds; corregir; medir tiempo | harvest_sim | ✅ | PR #25 (merge) |
| P6 | Unity: `TraceLoader` 2.3, `FieldGrid` (caminos y fuera), Terrain con alturas, mallas de `geo.formas` (código de `CultivoDesdeKML`), atribución, traces de G y pruebas | Unity | | |
| P7 | Integración G (C1, C2, C2b, C2c), métricas de compactación, experimentos (G, pendiente, con y sin R13), resultados, README y autoevaluación | harvest_sim | | |
| M1…M12 | Mejoras, en el orden del plan, solo después de P7 | ambos | | |

## Notas de avance

(Se agregan al terminar cada paso: qué salió, números medidos, problemas.)

- **P0+P1** (PR #20, en `development`): `SCHEMA_VERSION` sigue en `"2.2"` (lo usan `/api/salud` y Unity) y `SCHEMA_VERSION_MAPA = "2.3"`. El visor y el dashboard aceptan 2.3. Fixture: `tests/fixtures/trace_ejemplo_23.json`. 665 pruebas.
- **P2** (PR #21): mapa de 76 × 52 celdas de 12 m, rumbo común de 51.6° (UTM; las guías dan 56.7, 54.7 y 48.1 en UTM, y 57.5, 55.5 y 48.9 con la proyección de Oswaldo), 1762 de campo (A 353, B 487, C 922), −3.2 % de área, 14 soldaduras y 21 celdas de puente, bodega en [31, 50] y 8 bases. Reglas de celda afinadas: un obstáculo es una celda que lo toca; un camino gana al campo solo si su línea central pasa por el centro de la celda. La configuración del convertidor es `config/mapas/el_pueblito.convertidor.json` (JSON, no YAML). `construir_desde_config` ya llama a `mapa/relieve.py:agregar_alturas` si `dem` no es null (P4).
- **P3** (PR #22): `Config.mapa` (contenido + archivo + sha256), `politica.respetar_cultivo`, `mundo.bloqueadas_para`, `mundo.cultivo_en_pie()`, `mundo.zonas()` (C → cosechadora_1; A y B → cosechadora_2), `mundo.celdas_camino`, `mundo.fuera_de_campo`, `mundo.tamano_celda_m`. Escenario G: 2 + 2, capacidades 120/360, tasas 12/24. Humo: 1708 ticks, ~11 s, 0 colisiones. Caminos de las cosechadoras: 31 y 15 saltos no vecinos (bordes irregulares y arboleda): revisar en P5.

## ⏸ PAUSA (pedida por Joel): dónde quedé y cómo seguir

**Estado de los repos al pausar:**
- harvest_sim: `branch-joel` = `origin/development` = `eb65082` (merge del PR #22). Sin cambios sin commit. P0–P3 están en `development` (PR #20, #21 y #22, con merge y el CI en verde). 697 pruebas.
- Unity (`tc2008b/harvest-simu-visualization`, rama `terreno-2.3` = `origin/dev`): todavía sin cambios.

**Siguiente: P4 (relieve).** Todavía no hay nada escrito. El diseño ya está decidido:
1. Descargar (ya autorizado) solo la ventana de El Pueblito del COG:
   `/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N21_00_W103_00_DEM/Copernicus_DSM_COG_10_N21_00_W103_00_DEM.tif`
   con `rasterio` (ya instalado en `.venv`: 1.4.3; agregar `rasterio==1.4.3` a `requirements.txt`). Recortar a la zona y guardarlo en `config/mapas/el_pueblito_dem.tif` (caché chico, para regenerar sin red). Registrar la URL y la atribución de Copernicus.
2. Crear `src/harvest_sim/mapa/relieve.py` con `agregar_alturas(mapa, ruta_dem) -> list[str]` (líneas del reporte). `construir_desde_config` ya la llama si `"dem"` no es null.
   - Reproyecta con `rasterio.warp.reproject` (bilineal) a la cuadrícula girada, con `dst_crs = EPSG:32613` y una afín girada. Con θ = `geo.rumbo_grados`, s = celda y (E0, N0) = `geo.origen_utm`: `Affine(s·sinθ, −s·cosθ, E0, s·cosθ, s·sinθ, N0)`. Ojo: los centros de celda necesitan un desplazamiento de media celda, o se toma la esquina y se documenta.
   - Escribe `mapa["altura_m"]` (alto × ancho, 2 decimales) y agrega la atribución del DEM a `geo.atribucion`.
3. Poner `"dem": "el_pueblito_dem.tif"` en `config/mapas/el_pueblito.convertidor.json` y regenerar con `.venv/bin/python tools/kml_a_mapa.py --figura docs/figuras/terreno/el_pueblito_mapa.png`. La prueba `test_el_json_del_repo_esta_al_dia` exige que el JSON del repo sea el regenerado.
4. Consumo por pendiente:
   - en `config.py`, `COMBUSTIBLE_POR_DEFECTO["factor_pendiente"] = 0` (validar ≥ 0);
   - en `mundo.actualizar_combustible(agente, se_movio, desde=None)`, si hay `altura_m` y el agente subió: consumo × (1 + f · pendiente_% / 100), donde pendiente_% = Δh / tamano_celda_m · 100; al bajar, sin descuento;
   - en `simulacion.py`, pasar `desde=inicio[id]`.
5. Pruebas (`tests/test_relieve.py`):
   - las alturas coinciden con el DEM en 3 puntos de control;
   - con factor 0 el consumo no cambia (regresión A–F);
   - con factor > 0, subir cuesta más que bajar;
   - un trace de G con `altura_m` valida.
6. Actualizar la especificación §8: Unity interpola el terreno desde `altura_m`; no hace falta un RAW aparte.
7. Commit, PR «Terreno realista (4/5): relieve», CI y merge.

**Después:**
- **P5:** carro y cosechadora usan `bloqueadas_para` y R13 (el carro: `_bloqueadas(mundo)` en lugar de `bloqueadas_fijas` en ~10 lugares de `carro.py`, y `RESTRICCION R13_cultivo_en_pie` por tramo; la cosechadora prefiere camino y rastrojo en traslado, con respaldo a las fijas, y se cuenta cuántas veces cruza su cultivo). Correr G con 4 estrategias × 20 seeds usando el script de `scratchpad/corridas.py` (o rehacerlo) y medir colisiones, BLOQUEO, R12, R13 y tiempo.
- **P6:** Unity.
- **P7:** pruebas, experimentos y documentación.
- Después, M1–M12.

- **P4** (PR #24): DEM en `config/mapas/el_pueblito_dem.tif`; `mapa/relieve.py`; campo de 1705 a 1715 m (pendiente media de 1.5 %); `combustible.factor_pendiente`; `mundo.altura()` y `mundo.factor_pendiente()`. Con f = 2, G usa 1.6 % más combustible. `docs/plan_terreno.md` (del equipo) lleva el estado: actualizarlo en cada PR.
- **P5 en curso:** el carro usa `_bloqueadas(mundo)` y registra R13; la cosechadora, en traslado, evita el cultivo en pie (`cruces_cultivo` cuenta cuándo no puede). Sin commit todavía.
- **P5** (PR #25): 80 corridas de G (`tools/verificar_terreno.py`) con 0 colisiones, 0 BLOQUEO, 0 R12 y 0 carros sobre cultivo; el despacho anticipado baja el ocio 69 %. R13 no alarga rutas en las corridas (rodear en escalera mide igual en vecindad 4); hay una prueba con un caso construido.
- **Siguiente (antes de Unity): quitar el espejo.** En Unity, `FieldGrid` dibuja la celda (x, y) en (x·s, 0, −y·s), y la y de la cuadrícula hoy va a la IZQUIERDA de los surcos, así que El Pueblito saldría en espejo. Cambiar `convertir.Marco` para que la y vaya a la DERECHA (`y = dE·cosθ − dN·sinθ`; `E = E0 + x·sinθ + y·cosθ`, `N = N0 + x·cosθ − y·sinθ`), cambiar la afín de `relieve.py` a `Affine(s·sinθ, s·cosθ, E0, s·cosθ, −s·sinθ, N0)`, regenerar el mapa, actualizar los números de las pruebas y de la especificación (§5 y §13) y volver a correr `verificar_terreno`.
- **Espejo** (PR #26, merge): el eje y va a la DERECHA de los surcos. Mapa: 1772 de campo (A 364, B 489, C 919), −2.6 %, bodega [31, 1]. G: base 1692 ticks y 806 de ocio; anticipada 1481 y 390 (−52 %); 0 colisiones, 0 BLOQUEO, 0 R12, 0 carros sobre cultivo.
- **P6 en curso (Unity, rama `terreno-2.3`):** traces en `Assets/Data/Traces/terreno/` (ejemplo_23 y G base y anticipada_plus). Plan C#: TraceLoader acepta 2.3 y reglas con mapa; FieldGrid con caminos, fuera y alturas (`CellToWorld` suma la altura, `GroundHeight` bilineal); GroundBuilder con esquinas apoyadas en el relieve y sin cuadros de camino con mapa; CornField con la altura de cada planta; SceneryBuilder (cerca y árboles) con la altura; TerrainShapes nuevo (franjas de caminos de 4 m y contorno de lotes desde geo.formas); TraceClient acepta salud 2.2 o 2.3; atribución del DEM en el HUD; pruebas EditMode nuevas (TerrainTests.cs).
- **P6 (Unity), cambios escritos (sin commit):** TraceLoader (2.3, `desde22`, reglas con mapa), FieldGrid (`HasMap`, `HasRelief`, `BaseHeight` = mínima del campo, `GroundHeight` bilineal; `CellToWorld` suma la altura), GroundBuilder (esquinas apoyadas en el relieve, malla de pasto con relieve, sin cuadros de camino con mapa), CornField (y de cada planta), SceneryBuilder (sin cerca con mapa; árboles del margen sobre el relieve), TerrainShapes.cs nuevo (franjas de 4 m adaptadas de `Cinta` de Oswaldo y contorno de los lotes), WorldView (Shapes), TraceClient (salud 2.2 o 2.3), HUD (atribución de `geo.atribucion` en el panel del campo), pruebas en `Assets/Tests/EditMode/TerrainTests.cs`. Se corren con `~/Unity/Hub/Editor/6000.3.7f1/Editor/Unity -batchmode -projectPath harvest-simu-visualization -runTests -testPlatform EditMode -testResults <xml>` (sin `-nographics`).
- **P6** (GioMax102/harvest-simu-visualization PR #5, merge en `dev`; tabla del plan en harvest_sim PR #27): EditMode 55/55. Se revirtió `Placa_Agente.mat` (cambio automático de TextMeshPro).
- **P7** (harvest_sim PR #28): métrica `metricas.suelo_de_carros` (metros de carro sobre camino, rastrojo y cultivo; solo con mapa); `config/experimentos/terreno_g_{estrategias,pendiente,r13}.json` (340 corridas); `docs/resultados_terreno.md`; README, autoevaluación (sección nueva al final), especificación §13 y plan (P7 hecho). 711 pruebas.
  - G: anticipada_plus −55 % de ocio y −28 % de J; R13 cuesta de 1.4 % a 2.2 % de tiempo y evita 348 m (anticipada) y 864 m (anticipada_plus) sobre cultivo; base y subasta nunca pisarían cultivo. Pendiente: +0.8 % de combustible por unidad de f, sin cambio de tiempo.
  - Limitación: G es determinista (IC = 0).
- **Siguiente:** M1 (Q-learning para el despacho), en el orden de la sección 4b del plan, con G como caso principal, desactivada por defecto, una rama y un PR por mejora.
- **README** (PR #29, merge): correr_todos.sh con A–G (G sin comparación, `plots.py --sin-comparacion`), visor 2D con mapa 2.3, README revisado completo, mensaje de variación corregido.
- **M1** (PR #30, merge): `aprendizaje.py` (Q-learning y SARSA tabulares; una decisión por tramo de la tolva; γ = 0.999), `politica.aviso`/`qtabla`, `tools/entrenar_despacho.py`, tablas en `config/aprendizaje/`, `docs/especificacion_mejoras.md` y `docs/resultados_mejoras.md`.
  - G: SARSA −37 % de ocio contra anticipada; Q-learning no convergió en 60 episodios (+19 %).
  - D: −2 % a −3 % (el mejor umbral fijo solo gana 3 %).
  - Arreglos en el camino: decisión por tramo (no por celda), objetivo de Q-learning en el estado forzado, y el carro ya no encierra a la cosechadora en traslado (`mundo.paso_de`; A–G sin cambios).
- **Siguiente:** M2 (equilibrio de Nash), en el orden del plan.
- **Documento de temas del curso** (PR #31): `docs/temas_del_curso.md` (también en Claude Docs, privado).
- **M1 en Unity** (plan en `tc2008b/plan_m1_unity.md`):
  - Python (PR #32): evento `DECISION_DESPACHO` (estado, q, acción, origen), `config.aprendizaje` (tabla y sha256), métricas `decisiones_despacho`/`pedidos_tabla`/`pedidos_respaldo`/`cliffs_despacho`, validador, servidor con estrategias por escenario, exportación con qlearning/sarsa. 742 pruebas; A–G sin cambios; G SARSA sigue en 244 de ocio.
  - Unity (GioMax102/harvest-simu-visualization PR #6, merge en `dev`): cargador, `PlaybackState.Decisions`, `TickCues.Decisions`, placa «Q: pide carro», tarjeta con la última decisión, selector desde el servidor (y 6 opciones en la escena), métricas y leyenda; traces en `Assets/Data/Traces/mejoras/`; EditMode 69/69.
  - Las pruebas y la captura se corrieron en una copia (`scratchpad/unity_copia`) porque el editor estaba abierto. La primera corrida falló en 4 pruebas de la escena solo por la caché fría de la copia.
  - Documentos (PR #33): resultados con la captura, plan del equipo, temas del curso, autoevaluación y README.
- **Siguiente:** M2 (equilibrio de Nash).
- **Plan nuevo (prioridad sobre M2):** `tc2008b/plan_hileras_y_rutas.md`, sobre hileras reales y rutas de la industria.
  - Investigación: Fields2Cover (cabeceras → pasadas → orden snake/boustrophedon → Dubins), AgOpenGPS (líneas AB y vuelta en cabecera), tipos de vuelta (U/Ω/fishtail), descarga en marcha (Machine Sync, Raven, OutRun).
  - Fields2Cover 2.1.0 está en PyPI solo como código fuente (hay que compilar C++ con GDAL y OR-tools).
  - Medido en G: 102 entradas de lado a una hilera nueva cosechándola, 9 pasos de lado sobre cultivo, 12 vueltas de 180° en un tick.
  - Fases H0–H8. Decisiones abiertas: compilar o no Fields2Cover, cabecera primero o al final, y si la descarga en marcha entra en este plan.
- **Hileras y rutas** (plan en `tc2008b/plan_hileras_y_rutas.md`; Fields2Cover solo como referencia, cabecera primero):
  - H0 (#34): métrica `movimiento_cosechadoras`, bandera `politica.movimiento`.
  - H1–H3 (#35): `mapa/cobertura.py`, `mapa/dubins.py`, R14, `secuencia_alcanzable`, carro que espera.
  - H4 (#36): `rutas.astar_rumbo_tiempo`; costos de giro por máquina (`config.maquinas`).
  - H5 (#37): trace 2.4, evento `TRAYECTORIA`; visor y dashboard aceptan 2.4.
  - H7 (Unity #7, traces regenerados en #8): Catmull-Rom sobre la curva, orilla de la cabecera, maíz a 0.76 m. EditMode 75/75.
  - H8 (#38): `escenario_g_hileras`, experimento `hileras_g`, `docs/resultados_hileras.md`. Ticks +29–35 %, 0 entradas de lado, 0 pasos sobre cultivo, 0 vueltas instantáneas.
  - Atascos corregidos: el carro espera fuera de toda la ruta y sin plan; `progreso_de_giro`.
  - Falta: M1 reentrenado en `escenario_g_hileras` (corriendo, logs en `harvest_sim/runs/entrenar_gh_*.log`) y H6 (descarga en marcha).
- **2026-11-27:**
  - Revisé los cambios del equipo. Oswaldo hizo merge en Unity (#9: orillas de lote recortadas con LotShapes y tramos suaves por camino con RoadRoutes); respeta la prioridad de las vueltas 2.4, sin conflictos. Repos sincronizados (`dev` c799b65, `development` 5063142 → #39).
  - M1 con hileras (#39, CI de `development` en verde): tablas de `escenario_g_hileras`. Contra anticipada, SARSA −13.6 % de ocio y −6.4 % de tiempo; Q-learning −10.9 % y −2.0 %.
  - Sigue: H6, descarga en marcha.
- **H6, descarga en marcha** (harvest_sim #40, Unity #10). **Plan de hileras completo.**
  - `politica.descarga_en_marcha` (requiere hileras; actúa con subasta): cita en el lateral de la pasada actual o la siguiente, estado nuevo del carro `RECIBIENDO_EN_MARCHA`.
  - `escenario_g_en_marcha`; experimento `hileras_g_en_marcha`.
  - Con umbral fijo: ocio −19 % (anticipada) y −21 % (anticipada_plus, 1897 ticks y 340 de ocio, la mejor combinación). SARSA sin reentrenar con la bandera: ocio −9 %, pero tiempo +10 %.
  - En Unity, EditMode 84/84.
  - `Placa_Agente.mat` sigue modificado localmente (el cambio automático de TMP); no se subió ni se descartó.
  - Posible siguiente: reentrenar M1 con descarga en marcha. Después, M2 (equilibrio de Nash).
- **2026-11-30, cierre antes de M2:**
  - Revisión de los dos repos: 786 pruebas y Unity EditMode 84/84 en verde; los números de G de `docs/estado_y_pendientes.md` se reproducen (su «ocio» es `tiempo_ocioso_total`).
  - La hoja de ruta (`docs/plan_terreno.md`) se corrigió y ahora incluye el cierre K1–K5.
  - **K1:** `tests/test_regresion_g.py` y `tools/generar_regresion_g.py` (3 corridas de G, ~35 s, huella de todos los ticks).
  - Los traces de G y D de Unity estaban viejos:
    - `terreno/escenario_g__anticipada_plus` cambiaba de ruta desde el tick 641, con los mismos totales;
    - en los demás, solo faltaban llaves nuevas de `politica` y métricas nuevas.
    - Se regeneraron todos.
  - **K3:** `escenario_g_incertidumbre` y su experimento.
    - Con la seed 5 se atascaban las 4 estrategias: una cosechadora se llenaba sin acceso para carros.
    - Corrección: punto de espera con `_retorno` y `RESTRICCION R13`. Prueba en `test_terreno_integracion.py`.
    - Verificación: 4 configuraciones × 80 corridas sin fallas; G sin incertidumbre, idéntico.
    - Resultado: anticipada_plus −41 % de ocio (IC ±2.5 %) contra la base.
  - **K2:** tablas reentrenadas en `escenario_g_en_marcha` (15 min por algoritmo).
    - Sin incertidumbre: SARSA 160 de ocio y 1827 ticks; contra anticipada, −58 % de ocio (IC 0, una sola corrida real).
    - Con incertidumbre (`m1_despacho_en_marcha_incertidumbre`): SARSA −26.4 % ± 7.6 % de ocio y −6.4 % de tiempo. Es la cifra honesta.
  - **K4 (Unity #12):**
    - PlayMode 13/13, la primera vez que se corre.
    - La panorámica negra era el primer render en batch: terreno, pasto y maíz en negro (brillo 7 de 255). Se corrigió con `WarmUp` (3 renders descartados): ahora da 122 y las demás tomas no cambian.
    - Las pruebas de Unity dejan dos archivos de ruido: `Placa_Agente.mat` y el atlas dinámico de `LiberationSans SDF - Fallback.asset`. Se restauran con git.
  - **Sigue K5** (`development` → `main`): es la entrega y se confirma con Joel.
- **2026-11-30, G realista (R0–R7, harvest_sim #47–#51, Unity #14):**
  - Máquinas reales con fuente (fichas), tiempo real (k ticks por celda), rendimiento en kg, diésel por tiempo, trace 2.5 y métricas en horas, toneladas y litros.
  - Resultados (`docs/resultados_g_real.md`):
    - `anticipada_plus`: 2.84 h y 6 min de ocio, contra 3.10 h y 33 min de la base (20 seeds).
    - Descarga en marcha: −2.4 % de tiempo, pero +85 % de ocio y +17 % de diésel.
    - Sensibilidad: el carro vacío a 10 km/h en lugar de 15 multiplica el ocio por 2.5.
  - Corrección: con descarga en marcha, la cita del carro quedaba en el paso de la cosechadora (seeds 7–9).
- **2026-11-30, recomendación de flota (RF):**
  - Plan F1–F9 en `docs/planes/plan_finanzas_flota.md` (#52).
  - **F1 (#53):** campo rectangular generado (`campo`) y reparto balanceado entre cosechadoras con `real`.
  - Observación: en 6 ha, 2 de 10 corridas con despacho anticipado registraban un `BLOQUEO` (espera larga).
- **2026-12-01, F2 (tiempo de cálculo):**
  - Medición del 30 nov: 100 ha con 1+1 en 567 s; 100 ha con 2+2 y 200 ha no terminaban (se detuvieron a mano).
  - **No terminaban por atascos, no por lentitud:**
    - un carro en la bodega y otro en su única entrada;
    - dos carros de frente en un pasillo de una celda;
    - dos cargados tapando la salida de la bodega al vacío que estaba adentro.
  - Tres reglas nuevas, solo con `real` (detalle en `docs/decisiones.md`, 2026-12-01).
  - Optimización de las rutas con huellas idénticas: 50 ha pasa de 155 s a ~52 s; 100 ha con 2+2 tarda 200 s.
  - **Verificación:** 18 corridas de 10 a 200 ha, flotas de 1+2 a 4+4, todas al 100 %.
  - **Decisión:** s = 3 seeds y hasta 4 candidatas.
  - Cómo se encontró cada atasco: una sonda que guarda el estado de cada agente por tick y se detiene tras N `BLOQUEO` seguidos; se compara con el código anterior en un `git worktree` aparte.
  - **Sigue F3:** ficha de precios con fuentes.
- **2026-12-01, F3 (ficha de precios):**
  - `config/precios/mexico_2026.json`: 12 datos, 7 de ellos con fuente verificada el mismo día (Ley Agraria, Profeco, FIRA, la encuesta de Iowa, Ohio State y prensa de Jalisco). Las rentas por día, la pérdida diaria, la jornada y el campo por defecto son supuestos.
  - En México no hay tarifa publicada de renta por día de cosechadora ni de carro: se derivó de la tarifa por hectárea (`docs/decisiones.md`, 2026-12-01).
  - Hallazgo: con 4.5 t/ha la utilidad del ciclo es negativa a los precios de noviembre de 2026.
  - Las fuentes que no abrían (Justia 403, OSU y AOL 404) se reemplazaron por el PDF de la Cámara de Diputados y otro artículo de OSU. El PDF de Iowa se leyó con `pdftotext`.
  - **Sigue F4:** `datos/finanzas.py` (costos, ingreso y ganancia desde el trace).
- **2026-12-01, F4 (cuentas desde el trace):**
  - `datos/finanzas.py` con tres modos de cobro; «hora» por defecto, porque los días completos daban costos absurdos en campos chicos.
  - Se corrigió la doble resta de la pérdida por retraso que tenía el plan.
  - En G real y en 100 ha el costo de cosechar y el punto de equilibrio cuadran con FIRA (`docs/decisiones.md`).
  - Hallazgo: en 100 ha el tiempo casi no cuesta y gana la flota mínima.
  - **Sigue F5:** recomendación de flota con estimación rápida, IC y sensibilidad.
- **2026-12-01, F5 (recomendación de flota):**
  - `datos/flota.py` y `tools/recomendar_flota.py`.
  - La primera estimación suponía que un carro alcanzaba para 4 cosechadoras. Se calibró con 8 corridas limitadas por carros (eficiencia del carro 0.39) y con la interferencia entre cosechadoras (−4 puntos por cada una de más). Error final: ±11 %.
  - Resultados: en 50 y 100 ha gana 1+1, con diferencia significativa y sin cambiar con ningún precio ±20 %. Tiempo de cálculo: 2 y 5.5 min.
  - **Hallazgo:** con cobro por hora y 0.2 %/día de pérdida, el tiempo casi no cuesta. Antes de F6 hay que decidir con Joel si se agrega un plazo, pérdidas crecientes o una renta mínima por día (`docs/decisiones.md`, F5).
- **2026-12-01, plazo de cosecha (decidido con Joel):**
  - `--plazo-dias`: una flota que no termina en el plazo, en cualquiera de sus seeds, se descarta.
  - Resultados:
    - 100 ha sin plazo: 1+1;
    - 100 ha con 1 día: 2+2, y con jornadas de 8 h, 3+3;
    - 200 ha con 2 días: 4+3, con 2+2 y 2+3 descartadas; con jornadas de 12 h, 2+2.
  - Ahora la recomendación sí depende del tiempo.
  - **Sigue F6:** el servidor (campo, plazo y recomendación en segundo plano con avance).
- **2026-12-01, F6 (servidor):**
  - Rutas: simular un campo generado, `/api/economia`, `/api/campos/limites` y recomendaciones en segundo plano con fila y avance.
  - Una revisión en vivo con uvicorn parecía trabada: era la espera mal escrita de la prueba (buscaba `"error"`, que siempre aparece como `null`).
  - De paso, el pool de procesos pasó a `spawn` para no hacer `fork` desde un hilo.
  - **Sigue F7:** el dashboard económico y de flota.
- **2026-12-01, F7 (dashboard):**
  - `viz/dashboard_finanzas.py` y las rutas `/dashboard/{id}` y `/dashboard/simulacion`.
  - Se revisaron las gráficas generadas con los resultados reales (200 ha con plazo de 2 días, 6 ha). Se corrigió la barra de un solo día, que llenaba todo el ancho.
  - **Sigue F8:** el panel «Campo nuevo» en Unity.
- **2026-12-01, F8 (Unity, harvest-simu-visualization #15):**
  - Panel «Campo nuevo» con Simular, Recomendar flota (con avance), Reproducir recomendada y Dashboard.
  - EditMode 108/108, PlayMode 14/14 y una prueba de punta a punta con el servidor real (6 ha, plazo de 1 día, 5.6 s).
  - El panel se agregó a la escena con un método nuevo, sin reconstruir el HUD.
  - Ruido conocido restaurado: `Placa_Agente.mat` y el atlas de la fuente.
  - **Sigue F9:** `docs/resultados_finanzas.md`, especificación y README.
- **2026-12-01, F9 (resultados y documentación):**
  - `docs/resultados_finanzas.md`: flota recomendada para 25, 50, 100 y 200 ha, con y sin plazo, más supuestos y limitaciones.
  - Especificación §16 y README al día, con permiso de Joel.
  - Hallazgos:
    - sin plazo gana la flota mínima;
    - el plazo y la jornada deciden la flota;
    - la ganancia de la cosecha ronda 18 000–20 000 MXN/ha con cualquier flota;
    - con 4.5 t/ha el ciclo completo deja pérdida (equilibrio en ~11.4 t/ha, como FIRA);
    - en 200 ha la estimación rápida se queda corta 14–21 %; sin plazo, 200 ha también recomienda 1+1 (5 días).
  - **RF completo.** Lo que sigue está en `docs/estado_y_pendientes.md` §4.
- **2026-12-01, plan del selector de escenarios** (`docs/planes/plan_selector_escenarios.md`, propuesta):
  - Lo pidió Joel: en Unity aparecen 12 escenarios con nombre interno y no se entiende cuál usar.
  - Medido: tiempos y azar de cada escenario, y por qué los textos no pueden ir en los JSON de escenario (`cargar_config` rechaza llaves desconocidas y la configuración entra al trace).
  - Revisión del plan en tres vueltas:
    1. **Incoherencias:** el «(recomendado)» estaba en el título del catálogo y también lo agregaba Unity; ahora solo lo agrega Unity, por la bandera.
    2. **Huecos:** faltaba exigir que el catálogo describa todas las estrategias y anotar cuándo se midieron las duraciones.
    3. **Simulación a mano:** al elegir A, la semilla se desactiva y se manda 0; `Simulate` debe mandar el Id; `tiene_azar` de G real necesita leer la ficha del cultivo, porque el escenario crudo solo trae la ruta. Corregido.
  - Joel decidió las tres preguntas, con la opción recomendada en cada una: se ven los 12 escenarios ordenados y etiquetados; al abrir Unity se ve G real local (regenerado); las estrategias llevan nombres simples, con el nombre interno en el tooltip.
- **2026-12-01, selector de escenarios S1:**
  - `config/catalogo_escenarios.json` (12 escenarios y 6 estrategias), `servidor.tiene_azar` y `/api/escenarios` ordenado: G real primero y recomendado, después las versiones de estudio y al final A–F.
  - Tienen azar F, G con imprevistos y los dos de G real.
  - `tests/test_catalogo.py`.
  - **Sigue S2 (Unity).**
- **2026-12-01, selector de escenarios S2 y S3 (Unity #19):**
  - En Unity el selector muestra títulos y grupos y manda el Id; las estrategias llevan nombre simple; hay una sección «ESCENARIO»; la semilla se desactiva sin azar; al abrir se ve G real.
  - EditMode 115/115 y PlayMode 17/17, con las 2 pruebas de punta a punta pasando con el servidor real.
  - Encontrado al probar: el relleno `escenario_a` del selector se tomaba por elección previa (corregido); el encuadre de la vista previa suponía un campo chico (prueba corregida).
  - Captura en `docs/figuras/unity/selector_escenarios.jpg`. **Plan completo.**
- **2026-12-02, RF regenerado después de #64:**
  - 7 recomendaciones en ~1.5 h de reloj (dos a la vez, 11 procesos cada una).
  - Cambian las dos con plazo: 100 ha en 1 día → 3+3 (2+2 tarda 10.09 h); 200 ha en 2 días → 3+2 (4+3 empatada). Sin plazo, 1+1 en todos.
  - La estimación se queda corta hasta 34 % en 200 ha y el cálculo tarda ~3 veces más que antes de #64: los dos quedan como seguimiento.
  - `docs/resultados_finanzas.md` sin el aviso de números viejos.
