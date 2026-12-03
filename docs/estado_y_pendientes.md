# Estado del proyecto y pendientes para continuar

1 de diciembre de 2026, actualizado el 3 de diciembre (presentación final). Este documento basta para retomar el trabajo **solo con lo que está en los repositorios**: nada de lo necesario vive fuera de git.

## 1. Dónde quedó todo

| Bloque | Estado | Dónde |
|---|---|---|
| Primera y segunda entrega (A–F, estrategias, subasta, combustible, costo J, servidor) | Hecho | `docs/resultados_entrega2.md`, `docs/especificacion_*_entrega.md` |
| Terreno real (P0–P7): El Pueblito desde el KML, relieve, R12, R13, trace 2.3, Unity | Hecho | `docs/plan_terreno.md`, `docs/especificacion_terreno.md`, `docs/resultados_terreno.md` |
| M1: despacho aprendido (Q-learning y SARSA), también en Unity | Hecho | `docs/especificacion_mejoras.md`, `docs/resultados_mejoras.md` |
| Hileras reales y rutas de la industria (H0–H8 y H6: cabecera, pasadas, Dubins, A* con rumbo, trace 2.4, descarga en marcha) | Hecho | `docs/planes/plan_hileras_y_rutas.md`, `docs/resultados_hileras.md`, `docs/especificacion_terreno.md` §14 |
| Temas del curso: dónde se usa cada uno y con qué resultado | Hecho | `docs/temas_del_curso.md` |
| Cierre antes de M2: regresión de G (K1), M1 con descarga en marcha (K2), G con incertidumbre (K3) y PlayMode de Unity (K4) | Hecho | `docs/plan_terreno.md` §«Cierre antes de M2» |
| Entrega: `development` → `main` (K5) | Hecho (3 dic): `main` tiene todo, con la etiqueta `v1.0-final` en los dos repositorios | `docs/plan_terreno.md` |
| Segundo campo real: pivote en medio círculo (`escenario_medio_circulo`) | Hecho (3 dic): KML a mapa con estación de trabajo, configuración final y trace 2.5 en Unity | `README.md` §Resultados, `docs/especificacion_terreno.md` §3 |
| Flota por plazo para cosechar en los mapas reales (El Pueblito y medio círculo) | Hecho (3 dic, rama `oswaldo/flota-mapas-reales`): `POST /api/flota_por_plazo` elige la flota de mayor ganancia que termina antes del plazo (días de 8 h) y la verifica simulando; en Unity, «Plazo para cosechar» en la sección «ESCENARIO» | `docs/decisiones.md` (2026-12-03), `docs/manual_usuario.md` §7.2.1 |
| G realista (R0–R7): máquinas reales con fuentes, tiempo real, kg, litros, trace 2.5 y Unity | Hecho (harvest_sim #48–#50 y el PR de R7; Unity #14) | `docs/planes/plan_g_realista.md`, `docs/resultados_g_real.md` |
| Recomendación de flota por ganancia neta (RF) | Hecho (F1–F9, harvest_sim #53–#61 y el PR de F9; Unity #15): campo generado, rutas más rápidas y atascos corregidos, precios con fuente, cuentas en pesos, recomendación con plazo, servidor, dashboard y panel «Campo nuevo» | `docs/resultados_finanzas.md`, `docs/planes/plan_finanzas_flota.md`, `docs/especificacion_terreno.md` §16 |
| M2–M12 | **Pendiente** | `docs/plan_terreno.md` §«Mejoras»; plan detallado en `docs/planes/plan_terreno_detallado.md` §4b |

**Repositorios (ramas al cierre):**
- **`JoelMEsc/harvest_sim`:** `main` tiene todo (presentación final, etiqueta `v1.0-final`, 3 de diciembre).
- **`GioMax102/harvest-simu-visualization`:** `main` tiene todo (etiqueta `v1.0-final`). Unity 6000.3.7f1.

**Números de referencia (G, El Pueblito, seed 0; G no tiene incertidumbre, así que las 20 seeds dan lo mismo):**

| Configuración | Ticks | Ocio total (suma de las 2 cosechadoras) |
|---|---|---|
| Movimiento por celdas, `anticipada_plus` | 1463 | 360 |
| Hileras, `anticipada_plus` | 1966 | 433 |
| Hileras + descarga en marcha, `anticipada_plus` (la mejor) | 1897 | 340 |
| Hileras, SARSA | 1869 | 406 |
| Hileras + descarga en marcha, SARSA reentrenado (K2) | 1827 | 160 |

El trace también trae `tiempo_ocioso_cosechadora`, que es el promedio por cosechadora (la mitad de estos valores). Con incertidumbre (`escenario_g_incertidumbre`, 20 seeds) los números sí varían: ver `docs/resultados_terreno.md`.

## 2. Forma de trabajo acordada

- **Ramas:** se trabaja en `branch-joel` (harvest_sim) y en ramas de tema que salen de `dev` (Unity). Nunca un push directo a `development`, `dev` ni `main`.
- **Cambios:** un PR por paso o mejora, con CI en verde antes de hacer merge; quien abre el PR revisa el CI y hace el merge. Antes de empezar, sincronizar con `origin/development` y `origin/dev`, y revisar las ramas del equipo para no pisar trabajo ajeno.
- **Python es la única fuente de verdad:** Unity, el visor y el dashboard solo leen el trace o la API.
- **Toda mejora nueva queda desactivada por defecto,** para que A–F den lo mismo (`tests/test_regresion.py`). Las mejoras de terreno usan G como caso principal.
- **Planes:** sin reparto de tareas por persona; solo la técnica, los pasos, las pruebas y los riesgos.
- **Decisiones:** cada una va a `docs/decisiones.md`, con su alternativa y su porqué.
- **Datos externos:** todo dato externo lleva su fuente y su licencia (`geo.atribucion`).
- **Commits y PRs:** los commits hechos con Claude Code terminan con `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; las descripciones de PR, con la línea de Claude Code.
- **Ruido de Unity:** al correr Unity aparecen modificados `Assets/Art/Materials/Placa_Agente.mat` (TextMeshPro cambia `_ScaleRatioC`) y, con PlayMode, el atlas dinámico de `Assets/TextMesh Pro/Resources/Fonts & Materials/LiberationSans SDF - Fallback.asset`. No se suben; se restauran con git después de revisarlos.

## 3. Cómo correr y regenerar todo

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .     # incluye shapely, pyproj y rasterio (mapa y relieve)
pytest                                                   # 1053 pruebas (5 fallan solo en Windows)
bash scripts/correr_todos.sh                             # A–G, gráficas, experimentos y dashboard (~3 min con 24 núcleos)
```

| Para | Comando |
|---|---|
| Recomendar flota para un campo rectangular (100 ha: ~5.5 min con 12 procesos) | `python tools/recomendar_flota.py --largo 1000 --ancho 1000 [--plazo-dias 1] [--salida runs/flota.json]` |
| Dashboard económico de una recomendación o una corrida | `python viz/dashboard_finanzas.py --recomendacion runs/flota.json --salida runs/flota.html` (o `--trace`); con el servidor, `/dashboard/{id}` |
| Verificar reglas en G (4 estrategias × 20 seeds) | `python tools/verificar_terreno.py [--movimiento hileras] [--descarga-en-marcha]` |
| Cualquier experimento | `python tools/correr_experimento.py config/experimentos/<nombre>.json --procesos 16` (lista y propósito en el README) |
| Reentrenar M1 (~21 min por algoritmo en G) | `python tools/entrenar_despacho.py config/<escenario>.json --algoritmo {qlearning,sarsa} --episodios 60 --epsilon 0.2`; las tablas quedan en `config/aprendizaje/` y se versionan |
| Regenerar el mapa desde el KML y el DEM (sin red) | `python tools/kml_a_mapa.py --figura docs/figuras/terreno/el_pueblito_mapa.png`; el medio círculo, con `config/mapas/campo_medio_circulo.convertidor.json` como primer argumento |
| Traces para Unity | `python tools/exportar_traces_unity.py ../harvest-simu-visualization/Assets/Data/Traces/<carpeta> --escenarios ... --estrategias ... --seed 0`; se documentan en `Assets/Data/Traces/README.md` |
| Pruebas de Unity (con el editor cerrado; si está abierto, copiar el proyecto a otra carpeta y correr ahí) | `Unity -batchmode -projectPath harvest-simu-visualization -runTests -testPlatform EditMode -testResults <xml>`; hoy 173/173 (3 dic). Con `-testPlatform PlayMode`: 19/19; 2 son de punta a punta y solo prueban algo con el servidor encendido |
| Capturas de Unity | `Unity -batchmode -projectPath ... -executeMethod HarvestSim.Editor.HarvestCapture.CaptureFromCommandLine -captureDir <carpeta> -captureTrace <Assets/...json> -captureTick N [-captureFraction 0.5] [-captureHud] -quit` |

**Escenarios con mapa:**
- `escenario_g` (celdas);
- `escenario_g_hileras` (hileras; tiene tablas de M1);
- `escenario_g_en_marcha` (hileras + descarga en marcha; tiene tablas de M1);
- `escenario_g_incertidumbre` (celdas, con rendimiento variable y retrasos de mensajes);
- `escenario_g_real` y `escenario_g_real_incertidumbre` (máquinas reales, trace 2.5);
- `escenario_medio_circulo` (campo de pivote en medio círculo, con la configuración final: máquinas reales, hileras, velocidad por suelo y descarga en marcha).

**Regresión de G:** `tests/test_regresion_g.py`. Si un cambio a G es a propósito, se regenera con `python tools/generar_regresion_g.py` y se regeneran los traces de G de Unity.

## 4. Pendientes, en orden

### 4.1 Cerrar lo que quedó a medias

K1–K4 están hechas (30 de noviembre; detalle en `docs/plan_terreno.md` §«Cierre antes de M2» y en `docs/planes/bitacora.md`):
- **K1:** regresión de G.
- **K2:** M1 reentrenado con descarga en marcha. Con incertidumbre, SARSA da −26 % de ocio.
- **K3:** G con incertidumbre; corrigió un atasco de R13.
- **K4:** PlayMode 13/13 y la panorámica de las capturas.

Falta:

1. ~~Pasar `development` a `main` (K5)~~ **Hecho (3 dic):** presentación final en `main`, etiqueta `v1.0-final`.
2. **M1 con incertidumbre en G por celdas** (opcional). Las tablas se buscan por el nombre del escenario, y `politica.qtabla` es una sola ruta para los dos algoritmos; haría falta algo como `politica.qtabla_escenario`.
3. ~~Regenerar los resultados de RF~~ **Hecho (2 dic):** `docs/resultados_finanzas.md` ya usa el código de después de #64. Cambiaron las dos recomendaciones con plazo: 100 ha en 1 día pasa de 2+2 a 3+3 (2+2 tarda 10.09 h y ya no cabe en la jornada) y 200 ha en 2 días de 4+3 a 3+2 (4+3 empatada). Las de sin plazo siguen en 1+1.
4. **Seguimientos de RF** (opcionales; detalle en `docs/resultados_finanzas.md` §Limitaciones):
    - la estimación rápida se queda corta 14–34 % en 200 ha y hasta 19 % con varias cosechadoras en 50–100 ha (su calibración es de antes de #64): recalibrar la eficiencia del carro o la interferencia;
    - desde #64, 200 ha tarda ~85 min por recomendación y 100 ha ~25 min (antes 26–30 y 5–7): medir dónde se fue el tiempo, y después perfilar otra vez (A* con rumbo, BFS repetidos) o adelantar M12 (Rust);
    - revisar el rendimiento de la ficha del cultivo (4.5 t/ha) contra el SIAP de la región; la prensa de Jalisco reporta 7–13 t/ha;
    - pérdidas que crecen con el retraso (la curva de Ohio State) y una renta mínima por día, si Joel lo pide; el plazo de cosecha ya está.
5. **Con 4 carros, el medio círculo se atora** (3 dic): 1+4, 2+4, 3+4 y 4+4 no terminaron en más de 10 min (las demás flotas tardan 11–39 s), y la que llegó al tope de 8 h entregó 0 de 62 612 kg. Puede ser que 5 o más máquinas no quepan para salir del patio de la estación (8 bases en una franja de 2 celdas); falta confirmarlo. Por eso la flota por límite usa hasta 3 carros (`CALIBRACION_MAPAS`). En El Pueblito no se midió con 4 carros. También puede ser el mismo bloqueo del horizonte de rutas que atora 2+2 en campos de 20×14 o más. Hay que encontrar el atasco antes de subir el tope a 4 carros.

### 4.1a Selector de escenarios claro en Unity (hecho, 1 dic)

Se completaron los pasos S1–S3 de `docs/planes/plan_selector_escenarios.md` (harvest_sim #67, Unity #19):
- un catálogo con títulos y descripciones que no entra al trace;
- `/api/escenarios` con esos datos;
- en Unity, títulos, grupos, la sección «ESCENARIO», la semilla según haya azar y G real al abrir.

### 4.1b Bot de Telegram y tiempo real (otra parte del equipo)

Decisiones tomadas con Joel el 1 de diciembre (`docs/decisiones.md`). La guía para el bot es `docs/guia_bot_telegram.md`: sus fases 1 y 2 funcionan con las rutas que ya existen. El plan del servidor en tiempo real es `docs/planes/plan_tiempo_real.md`, con los pasos T0–T7; es la mejora M4, con una parte de M3.

- **Fase 1 (comandos), hecha (2 dic):** `bot/` con `/estado`, `/ayuda`, `/escenarios`, `/correr`, `/campo` y `/recomendar` sobre la API REST, integrada con las correcciones de `docs/planes/plan_integrar_bot.md`. El dashboard llega como archivo HTML adjunto. Tutorial en `docs/tutorial_bot_telegram.md`. Falta probarlo con un bot real.
- **Siguiente:** que Unity reproduzca lo que corre el bot (`docs/pendientes_sincronizacion_bot_unity.md`, decisiones abiertas), la fase 2 (lenguaje natural) y el control en vivo, que depende de `plan_tiempo_real.md`.

### 4.2 Mejoras M2–M12 (en este orden; el detalle está en `docs/plan_terreno.md` §«Mejoras»)

| # | Mejora | Idea |
|---|---|---|
| M2 | Equilibrio de Nash | La competencia de dos carros por un servicio como un juego de «compartir contra acaparar»: pagos sacados de corridas, equilibrios con `nashpy` y precio de la anarquía. **Es el objetivo del curso que falta** (`docs/temas_del_curso.md` §8). |
| M3 | Fallas de comunicación visibles | Pérdida y retraso de mensajes, mostrados en Unity |
| M4 | Variables en tiempo real por WebSockets | |
| M5 | Logs accesibles para análisis | |
| M6 | Dashboard web por túnel | |
| M7 | Clima | |
| M8 | Análisis financiero integral | |
| M9 | Análisis desde imagen satelital | |
| M10 | Visión computacional | |
| M11 | Reportes financieros con RAG | |
| M12 | Rust para eficiencia | |

Reglas para todas: desactivadas por defecto, una rama y un PR por mejora, con pruebas, y G como caso principal.

### 4.3 Propuestas de la retro de la semana 3 (profesor), todavía sin hacer

Las 4 preguntas de la retro ya están respondidas: la 1, la 2 y la 4 en `docs/resultados_entrega2.md`; la 3 con M1. Además, la retro propuso para nuestro proyecto:

- **Ideas de aprendizaje automático:**
    1. tiempo de ciclo del carro (regresión);
    2. probabilidad de llenado en k ticks (clasificación);
    3. cuantiles de espera (p90);
    4. regímenes de operación (k-means);
    5. importancia de variables con random forest;
    6. frontera de parámetros con proceso gaussiano;
    7. anomalías en traces (isolation forest);
    8. predicción de bloqueos cerca de la bodega;
    9. mapa de rendimiento por celda;
    10. modelo sustituto del número de carros.
- **Ideas de Q-learning** (M1 ya cubre el «cuándo pedir»):
    1. atención de varias tolvas (cuál aviso atender);
    2. celda donde estacionar el carro;
    3. cuándo salir de la bodega;
    4. asignación carro–cosechadora;
    5. orden de cosecha dentro de la serpentina.
- **Advertencia de la retro:** el aprendizaje entrenado con el propio simulador aprende sus supuestos. Por eso siempre se compara contra una regla simple, como se hizo en M1.

### 4.4 Limitaciones conocidas (posibles mejoras)

- **Velocidad del carro:** el carro avanza una celda por tick, igual que la cosechadora, aunque en el campo va a ~10 km/h. Su velocidad solo cuenta en los giros (`docs/resultados_hileras.md`).
- **Supuestos sin calibrar:** el radio de giro (7.5 y 6 m) y las velocidades de `config.maquinas` son valores típicos. Medirlos con una máquina real daría números absolutos más confiables.
- **Fields2Cover:** se usó como referencia de diseño, sin compilarlo; en PyPI solo hay código fuente y exige GDAL y OR-tools. Compilarlo permitiría comparar numéricamente cabeceras, pasadas y largos de vuelta con los nuestros.
- **DEM:** es un modelo de superficie (DSM), así que en la orilla del predio sobreestima la pendiente.
- **Compactación:** cuenta metros, no peso, ni cuántas veces se pasa por la misma celda.
- **Recompensa de M1:** solo mira el ocio de la cosechadora que decide, no el combustible del carro.
- **Temas del curso sin usar** (`docs/temas_del_curso.md` §8): juegos repetidos y bayesianos, elección social, estigmergia, *blackboard*, *broadcast* y shaders.

## 5. Planes e historia

| Documento | Qué es |
|---|---|
| `docs/planes/plan_terreno_detallado.md` | Plan completo del terreno y de las mejoras M1–M12, con el estado inicial y las decisiones de diseño |
| `docs/planes/plan_hileras_y_rutas.md` | Investigación (Fields2Cover, AgOpenGPS, Dubins, descarga en marcha) y fases H0–H8 |
| `docs/planes/plan_m1_unity.md` | Cómo se llevó M1 a Unity |
| `docs/planes/plan_datos_entrega2.md`, `plan_integracion_entrega2.md` | Planes de la segunda entrega (históricos) |
| `docs/planes/plan_g_realista.md` | G realista: máquinas reales, tiempo real, kg y litros (R0–R7) |
| `docs/planes/plan_finanzas_flota.md` | Costos, ganancia y recomendación de flota (F1–F9), con el estado al inicio |
| `docs/planes/bitacora.md` | Bitácora paso a paso de terreno, M1, hileras, cierre K, G realista y RF: qué se hizo, qué falló y cómo se corrigió |
| `docs/decisiones.md` | Todas las decisiones de diseño |
