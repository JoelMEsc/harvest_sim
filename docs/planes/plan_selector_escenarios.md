# Plan: un selector de escenarios claro para un usuario nuevo

> **Estado: completo (1 de diciembre de 2026).** S1 en harvest_sim #67, S2 en harvest-simu-visualization #19 y S3 en el PR de documentos. Toca los dos repos: harvest_sim (catálogo y `/api/escenarios`) y harvest-simu-visualization (HUD y `TraceClient`). Joel tomó las tres decisiones de la sección 8.

## 1. Objetivo y «listo cuando»

**Problema.** En Unity, el selector de la barra superior muestra los 12 archivos de `config/` con su nombre interno:
- `escenario_a` … `escenario_f`;
- `escenario_g`, `escenario_g_hileras`, `escenario_g_en_marcha` y `escenario_g_incertidumbre`;
- `escenario_g_real` y `escenario_g_real_incertidumbre`.

Un usuario nuevo no sabe:
- cuál es el campo real y cuáles son versiones de estudio;
- qué cambia entre las seis variantes de G;
- cuánto va a tardar cada una (de menos de 1 s a 40 s);
- si la semilla sirve de algo.

Las estrategias tienen el mismo problema: `base`, `subasta`, `anticipada`, `anticipada_plus`, `qlearning` y `sarsa`.

**Listo cuando:** un usuario que abre Unity por primera vez, con el servidor encendido:
1. Ve primero **«El Pueblito · máquinas reales (recomendado)»**, ya seleccionado, y entiende en una línea qué es sin leer documentación.
2. Al elegir cualquier escenario, el panel lateral le dice:
   - qué es, en una o dos frases;
   - cuánto tarda la simulación, aproximadamente;
   - si la semilla cambia el resultado. Si no lo cambia, el campo de la semilla aparece desactivado y lo explica.
3. Las estrategias aparecen con nombres que se entienden, como «Aviso anticipado + desde la bodega», con la recomendada marcada y una explicación al pasar el cursor.
4. Las versiones de estudio y los escenarios de prueba de las entregas siguen disponibles, pero no estorban: van después y con su etiqueta («Estudio · …», «Prueba · …»).
5. Al abrir Unity, antes de simular, se ve G real con `anticipada_plus` desde un trace local (regenerado con el código actual).
6. Sin servidor, todo sigue funcionando como hoy, con los nombres internos.
7. No cambia ningún resultado: `test_regresion.py` y `test_regresion_g.py` siguen idénticos. Pruebas nuevas en verde en los dos repos (EditMode y PlayMode).

## 2. Estado inicial (medido el 1 de diciembre de 2026, después de #64 y Unity #18)

| Escenario | Qué es en realidad | Trace | Con azar | Tarda (`anticipada_plus`) |
|---|---|---|---|---|
| `escenario_a` | Cuadrícula 8×7, 1 cosechadora + 1 carro (primera entrega) | 2.2 | No | < 0.1 s |
| `escenario_b` | Cuadrícula 10×9, 1+1, tolvas más grandes | 2.2 | No | < 0.1 s |
| `escenario_c` | Cuadrícula 8×7, 1+1, tolvas chicas y transferencia lenta | 2.2 | No | < 0.1 s |
| `escenario_d` | Cuadrícula 10×8, 2 cosechadoras + 1 carro | 2.2 | No | < 0.1 s |
| `escenario_e` | Cuadrícula 9×8, 2+2, con obstáculos | 2.2 | No | < 0.1 s |
| `escenario_f` | Cuadrícula 12×9, 2+2, obstáculos, combustible escaso e imprevistos | 2.2 | Sí | 0.2 s |
| `escenario_g` | El Pueblito en cuadrícula, celda por celda (sin hileras ni tiempo real) | 2.3 | No | 5.5 s |
| `escenario_g_hileras` | El Pueblito con hileras, cabeceras y vueltas | 2.4 | No | 4.9 s |
| `escenario_g_en_marcha` | Como el anterior, más descarga en marcha | 2.4 | No | 4.9 s |
| `escenario_g_incertidumbre` | El Pueblito en cuadrícula con rendimiento variable y mensajes retrasados | 2.3 | Sí | 8.0 s |
| `escenario_g_real` | El Pueblito con máquinas reales (S7 700 y Kinze 1121), tiempo real, kg y litros | 2.5 | Sí (rendimiento variable por celda) | 37 s |
| `escenario_g_real_incertidumbre` | Lo anterior, más imprevistos y descarga en marcha | 2.5 | Sí | 29 s |

**Brechas:**

| Pieza | Hoy | Falta |
|---|---|---|
| Escenarios (`config/escenario_*.json`) | Sin título ni descripción. `cargar_config` rechaza llaves desconocidas (`config: campo desconocido …`), y la configuración entra completa al trace (`simulacion.py`, `config_trace = asdict(config)`) | Un lugar para el título y la descripción **que no entre al trace** |
| `GET /api/escenarios` | `{"nombre", "parametros", "estrategias"}` por escenario, más la lista general `estrategias` | Título, descripción, grupo, orden, duración aproximada, si tiene azar y la estrategia sugerida; nombres de las estrategias |
| `TraceClient.ParseScenarios` | Devuelve nombres y estrategias por escenario | Leer los campos nuevos y seguir aceptando la respuesta vieja |
| `SimulationHUD.SetScenarios(List<string>)` | Muestra el nombre interno; `TraceClient.Simulate` toma **el texto de la opción** como nombre del escenario (líneas 189–190) | Mostrar el título y guardar el nombre interno aparte (el texto deja de servir como clave) |
| `SyncSelectors` y `HudFormat.Subtitle` | Buscan y muestran `trace.Scenario` (el nombre interno) | Usar el título si se conoce |
| Semilla | Siempre activa | Desactivada y explicada cuando el escenario no tiene azar |
| Trace inicial | `Assets/Data/Traces/escenario_a.json` (`PlaybackController.initialTrace`) | El trace local de G real con `anticipada_plus`, regenerado después de #64 (decisión 8.2) |

## 3. Investigación

No hace falta investigar fuera del proyecto; las guías de usabilidad dicen lo mismo:
- nombres que describen el contenido;
- una opción recomendada por defecto;
- lo avanzado separado;
- el costo visible antes de elegir (aquí, el tiempo de espera).

Lo que se adopta del propio proyecto: el panel «Campo nuevo» ya muestra un resumen debajo de los campos (hectáreas y horas del plazo), y aquí se hace lo mismo con el escenario.

## 4. Restricciones

- **Regresión:** el catálogo no puede entrar al trace ni a `cargar_config`. A–F siguen idénticos byte a byte, y G y G real conservan su huella.
- **Los nombres internos no cambian** (`escenario_g_real`…). Aparecen en documentos, experimentos, tablas Q (`config/aprendizaje/qtabla_*_escenario_g.json`), traces exportados a Unity y pruebas. Cambiarlos rompería todo eso para un beneficio que el título ya da.
- **Compatibilidad entre repos:**
  - Un Unity viejo con un servidor nuevo ignora los campos nuevos y sigue funcionando.
  - Un Unity nuevo con un servidor viejo, o sin servidor, usa los nombres internos, como hoy.
- **Una sola fuente:** los textos viven en harvest_sim. Unity no tiene una copia propia de los títulos, salvo el respaldo sin servidor, que son los nombres internos.
- **Archivos del equipo:** el catálogo es un archivo nuevo; no se editan los JSON de escenario.

## 5. Diseño y decisiones

### D1. El catálogo: `config/catalogo_escenarios.json`

Lo lee solo el servidor; la simulación no lo usa:

```json
{
  "duraciones_medidas": "2026-12-01, anticipada_plus, después de #64",
  "grupos": {
    "principal": {"titulo": "Campo real", "orden": 1},
    "estudio":   {"titulo": "Versiones de estudio de El Pueblito", "orden": 2},
    "prueba":    {"titulo": "Escenarios de prueba (entregas 1 y 2)", "orden": 3}
  },
  "escenarios": {
    "escenario_g_real": {
      "titulo": "El Pueblito · máquinas reales",
      "descripcion": "El campo real de Teocaltiche, Jalisco (25.5 ha), con una cosechadora John Deere S7 700 y un carro Kinze 1121 a su velocidad real. El reloj va en horas y el grano en toneladas.",
      "grupo": "principal", "orden": 1, "recomendado": true,
      "duracion_aprox_s": 40, "estrategia_sugerida": "anticipada_plus"
    }
  },
  "estrategias": {
    "anticipada_plus": {"titulo": "Aviso anticipado + desde la bodega", "descripcion": "La cosechadora pide carro antes de llenarse y el carro sale directo de la bodega a la siguiente; es la que menos espera.", "recomendada": true}
  }
}
```

Textos propuestos (se revisan en el PR):

| Escenario | Título | Grupo |
|---|---|---|
| `escenario_g_real` | El Pueblito · máquinas reales (Unity agrega «(recomendado)» por la bandera `recomendado`) | principal |
| `escenario_g_real_incertidumbre` | El Pueblito · máquinas reales con imprevistos | principal |
| `escenario_g` | El Pueblito · cuadrícula simple | estudio |
| `escenario_g_hileras` | El Pueblito · con hileras y vueltas | estudio |
| `escenario_g_en_marcha` | El Pueblito · hileras y descarga en marcha | estudio |
| `escenario_g_incertidumbre` | El Pueblito · cuadrícula con imprevistos | estudio |
| `escenario_a` … `escenario_f` | Prueba A · campo chico, 1 cosechadora y 1 carro; … ; Prueba F · combustible escaso e imprevistos | prueba |

| Estrategia | Título |
|---|---|
| `base` | Reactiva: pide carro al llenarse |
| `subasta` | Subasta entre carros |
| `anticipada` | Aviso anticipado |
| `anticipada_plus` | Aviso anticipado + desde la bodega (Unity agrega «(recomendada)» por la bandera) |
| `qlearning` | Aprendida (Q-learning) |
| `sarsa` | Aprendida (SARSA) |

- **Por qué un archivo aparte y no una llave `descripcion` en cada escenario:** `cargar_config` la rechazaría. Y si se permitiera, entraría a `config_trace` y cambiaría los bytes de A–F, que es justo lo que la regresión prohíbe.
- **Por qué no los textos en Unity:** habría dos copias, una en cada repo, y se desincronizarían con el primer escenario nuevo.

### D2. «Con azar» se calcula, no se escribe

`servidor.tiene_azar(config) -> bool` es verdadero si:
- la sección `incertidumbre` tiene algo distinto de cero (`duracion_extra_maxima`, `retraso_mensajes.probabilidad`, …); o
- trae `real` con un cultivo de `cv_rendimiento > 0` (el mapa de rendimiento depende de la semilla). El escenario crudo solo trae la ruta de la ficha (`real.cultivo`), así que `tiene_azar` la carga con `fichas.cargar_ficha` para leer el valor, sin pasar por `cargar_config`, que armaría todo el mapa.

Así no puede quedar mal escrito en el catálogo. **Prueba:** para A–E (sin azar) dos semillas dan la misma huella; para F y para `escenario_g_incertidumbre`, dan huellas distintas. Son corridas rápidas; G real no se corre en la prueba, se revisa su regla.

### D3. `GET /api/escenarios`, compatible

Cada escenario agrega: `titulo`, `descripcion`, `grupo`, `orden`, `recomendado`, `duracion_aprox_s`, `con_azar` y `estrategia_sugerida`.
- La respuesta suma `grupos` y `estrategias_info` (`{id: {titulo, descripcion, recomendada}}`).
- La lista sale **ordenada** por grupo y orden.
- Lo que ya existía (`nombre`, `parametros`, `estrategias` y la lista general) no cambia.
- **Un escenario de `config/` sin entrada en el catálogo** aparece igual, con su nombre interno como título y en el grupo «prueba». Una prueba del repo exige que todos tengan entrada, para que el olvido se note en el CI y no en Unity.

### D4. Unity: el selector, el panel y la semilla

- **`ScenarioInfo` y `TraceClient.ParseCatalog(JToken)`:**
  - devuelve una lista ordenada de `ScenarioInfo` (Id, Title, Description, Group, Order, Recommended, DurationSeconds, Seeded, SuggestedStrategy, Strategies) y un diccionario de `StrategyInfo`;
  - con una respuesta vieja (una lista de nombres, o sin los campos nuevos), arma el `ScenarioInfo` con Title = Id;
  - `ParseScenarios` se conserva, porque lo usa `DespachoAprendidoTests`.
- **`SimulationHUD.SetScenarios(IReadOnlyList<ScenarioInfo>)`:**
  - las opciones muestran el título; los de estudio y de prueba llevan su grupo al frente («Estudio · …», «Prueba · …»);
  - el HUD guarda la lista para traducir índice → Id;
  - `SelectedScenarioId` reemplaza a `options[value].text` en `TraceClient.Simulate` y `SyncStrategies`;
  - al cargar, se selecciona el `recomendado` si no había selección.
- **Estrategias:**
  - `SetStrategies` muestra el título de cada una («… (recomendada)») y guarda el Id;
  - al cambiar de escenario se preselecciona su `estrategia_sugerida`;
  - un tooltip sobre el selector muestra la descripción de la estrategia elegida (`HudTooltip`, que ya existe).
- **Panel lateral, sección nueva «ESCENARIO»** (arriba de «AGENTES»): título, descripción y una línea «Tarda unos 40 s · la semilla cambia el resultado», o «… · sin azar: la semilla no cambia nada».
- **Semilla:** si el escenario no tiene azar, el campo queda desactivado con el texto «sin azar», y el valor se manda igual (0).
- **Encabezado:** `HudFormat.Subtitle` usa el título del escenario si está en el catálogo, por ejemplo «El Pueblito · máquinas reales · Aviso anticipado + desde la bodega · semilla 0». `SyncSelectors` busca por Id.
- **El ancho del selector** pasa de 190 a ~260 px en `HarvestHudBuilder.BuildTopBar`, para que quepan los títulos. Se revisa con una captura que no se encime con «Campo nuevo» ni con el estado del servidor a 1600×900.
- **Escena:** el HUD cambia, así que hace falta una forma de aplicarlo sin reconstruir todo. Como con «Campo nuevo»: `HarvestHudBuilder` construye la sección y un método de editor la agrega a la escena (`Harvest Sim > Actualizar selector de escenarios`).

### D5. Lo que no cambia

- No se quita ningún escenario ni se renombra un archivo.
- El panel «Campo nuevo» queda igual: ya es el camino para un campo propio.
- El visor 2D y el dashboard siguen con los nombres internos. Pueden usar el catálogo después; queda fuera de este plan.

## 6. Pasos

| Paso | Qué | Listo cuando |
|---|---|---|
| S1 ⚡ | harvest_sim: `config/catalogo_escenarios.json`, `tiene_azar`, `/api/escenarios` con los campos nuevos | `pytest` en verde; regresión idéntica; pruebas nuevas (abajo) |
| S2 | Unity: `ScenarioInfo`, `ParseCatalog`, el selector por Id, las estrategias con título, la sección «ESCENARIO», la semilla y el trace inicial de G real (regenerado) | EditMode y PlayMode en verde; prueba de punta a punta con el servidor; captura |
| S3 | Documentos | README de los dos repos, especificación §14 (respuesta de `/api/escenarios`) y decisiones |

### S1. Catálogo y servidor (harvest_sim, un PR)

- **Dónde:**
  - `config/catalogo_escenarios.json` (nuevo);
  - `src/harvest_sim/servidor.py`: `cargar_catalogo()` (con caché, como las fichas de precios), `tiene_azar(config)` y `listar()` ordenado y con los campos nuevos.
- **Pruebas que se rompen:** ninguna. `test_lista_de_escenarios_y_estrategias` revisa nombres y estrategias, y siguen ahí.
- **Pruebas nuevas** (`tests/test_servidor.py` o `tests/test_catalogo.py`):
  - todo `config/escenario_*.json` tiene entrada, y el catálogo no menciona escenarios que no existen;
  - todo grupo usado existe;
  - toda `estrategia_sugerida` es una de las estrategias del escenario;
  - hay exactamente un `recomendado`;
  - `estrategias` describe todas las estrategias que el servidor puede ofrecer (`ESTRATEGIAS` y `ESTRATEGIAS_APRENDIDAS`), y solo una está marcada como recomendada;
  - `tiene_azar`: A–E no, F sí, `escenario_g_incertidumbre` sí, `escenario_g_real` sí. Para A y F además se comparan dos semillas;
  - `/api/escenarios` viene ordenado (principal → estudio → prueba), con los campos nuevos, y un escenario sin entrada cae en «prueba» con su nombre interno;
  - el catálogo no entra al trace (la huella de A no cambia con el catálogo presente).
- **Riesgo:** que `duracion_aprox_s` envejezca, como ya pasó con G real, que bajó de 2.84 h a 2.58 h con #64. Es aproximada, va redondeada («unos 40 s») y el catálogo dice cuándo se midió.

### S2. Unity (harvest-simu-visualization, un PR)

- **Dónde:**
  - `Assets/Scripts/Playback/TraceClient.cs` (`ParseCatalog`, `Simulate` y `SyncStrategies` por Id);
  - `Assets/Scripts/UI/SimulationHUD.cs` (`SetScenarios`, `SetStrategies`, `SelectedScenarioId`, sección «ESCENARIO», semilla);
  - `Assets/Scripts/UI/HudFormat.cs` (`Subtitle` con título; `ScenarioSummary`, «Tarda unos 40 s · …»);
  - `Assets/Editor/HarvestHudBuilder.cs` (ancho del selector, sección del panel y el método para agregarla a la escena);
  - `Assets/Editor/HarvestSceneBuilder.cs` (el menú).
- **Pruebas que se rompen:** las que lean `scenarioDropdown.options[...].text` como nombre interno, si las hay. Se revisan con `grep` antes de empezar y se cambian a `SelectedScenarioId`.
- **Pruebas nuevas:**
  - **EditMode:**
    - `ParseCatalog` con la respuesta nueva, con la vieja (lista de nombres) y con un escenario sin catálogo;
    - el orden;
    - `ScenarioSummary` con y sin azar;
    - `Subtitle` con título.
  - **PlayMode:**
    - con un catálogo fijo, el selector muestra los títulos y el recomendado queda seleccionado;
    - al elegir A, la semilla queda desactivada y la estrategia sugerida queda puesta;
    - `Simulate` pide `escenario_a` y no su título;
    - de punta a punta con el servidor encendido (se omite sin él): el primero es «El Pueblito · máquinas reales».
- **Captura:** con `-captureHud`, el selector abierto o la sección «ESCENARIO», para revisar que nada se encime.
- **Riesgo:** el texto de la opción deja de ser la clave. Cualquier código que lo use como nombre se rompe en silencio. Mitigación: buscar todos los usos de `scenarioDropdown.options` y `strategyDropdown.options` y cambiarlos en el mismo PR, con una prueba de que `Simulate` manda el Id.

### S3. Documentos

- **README de harvest_sim** («Ver una corrida en Unity») y **README de Unity:** qué escenario elegir primero y qué son los grupos.
- **`docs/especificacion_segunda_entrega.md` §14:** la respuesta nueva de `/api/escenarios`.
- **`docs/decisiones.md`:** catálogo aparte; nombres internos sin cambiar; azar calculado.

## 7. Riesgos globales

| Riesgo | Mitigación |
|---|---|
| Regresión (el catálogo se cuela al trace) | El catálogo lo lee solo el servidor, con una prueba de huella; `test_regresion.py` y `test_regresion_g.py` en el PR |
| Un escenario nuevo sin descripción | La prueba de S1 exige que todos tengan entrada |
| Unity viejo y servidor nuevo, o al revés | Campos solo agregados; respaldo con nombres internos; pruebas con las dos respuestas |
| Los títulos no caben en la barra superior | Ancho nuevo y revisión con captura; si no alcanza, títulos más cortos en el catálogo (sin tocar código) |
| El ruido de Unity (`Placa_Agente.mat`, el atlas de la fuente) | Se revisa y se restaura, como siempre |
| La escena se reescribe al guardar | Un método que solo agrega lo nuevo, como con «Campo nuevo»; se cuentan los objetos quitados (deben ser 0) |

## 8. Decisiones (tomadas por Joel, 1 dic 2026)

1. **Lista del selector:** se ven los 12 escenarios, ordenados y con su grupo al frente («Estudio · …», «Prueba · …»), con el recomendado arriba y ya seleccionado. Descartado: mostrar solo los principales con una casilla «Ver todos», porque escondía lo que el equipo usa para comparar.
2. **Lo que se ve al abrir Unity:** el trace local de G real con `anticipada_plus`. En S2:
   - se regenera con `python tools/exportar_traces_unity.py ../harvest-simu-visualization/Assets/Data/Traces/g_real --escenarios escenario_g_real --estrategias base anticipada_plus --seed 0`, porque el que hay es de antes de #64;
   - se asigna a `PlaybackController.initialTrace` en la escena.

   Descartado: seguir con `escenario_a`, que se ve como una cuadrícula chica de prueba.
3. **Estrategias en lenguaje simple:** con los títulos de D1; el tooltip muestra qué hace y su nombre interno. Descartado: los nombres internos.

## 9. Verificación y seguimiento

**Verificación final:**
- [ ] Con el servidor encendido, Unity abre con «El Pueblito · máquinas reales» seleccionado y la estrategia recomendada puesta.
- [ ] Al elegir cada uno de los 12 escenarios, la sección «ESCENARIO» muestra su descripción, su duración y si tiene azar; la semilla se activa o desactiva según corresponda.
- [ ] Simular cualquiera manda su nombre interno, y la corrida se carga y se reproduce.
- [ ] Sin servidor, el selector muestra los nombres internos y se reproduce el trace local de G real.
- [ ] `pytest`, `test_regresion.py` y `test_regresion_g.py` en verde; EditMode y PlayMode en verde; captura revisada.

| Paso | Estado | PR |
|---|---|---|
| S1 | Hecho: catálogo, `tiene_azar` y `/api/escenarios` ordenado; `tests/test_catalogo.py` | PR de S1 |
| S2 | Hecho: `ScenarioCatalog`, selector por Id con títulos y grupos, estrategias con nombre simple y tooltip, sección «ESCENARIO», semilla según el azar y G real al abrir; EditMode 115/115 y PlayMode 17/17 | Unity #19 |
| S3 | Hecho: README de los dos repos, especificación §14, decisiones y captura (`docs/figuras/unity/selector_escenarios.jpg`) | PR de S3 |

**Supuestos verificados (1 dic 2026):**
- `cargar_config` rechaza llaves desconocidas (`config.py`, «campo desconocido»).
- La configuración entra al trace (`simulacion.py`, `config_trace = asdict(config)`).
- `TraceClient.Simulate` usa el texto de la opción como nombre del escenario (`TraceClient.cs`, líneas 189–190).
- `ParseScenarios` lo usa `DespachoAprendidoTests`.
- El trace inicial es `escenario_a.json`.
- Existe un trace local de G real en `Assets/Data/Traces/g_real/`.
- Los tiempos y el azar de la tabla de la sección 2 salen de una corrida de cada escenario con `anticipada_plus`.
