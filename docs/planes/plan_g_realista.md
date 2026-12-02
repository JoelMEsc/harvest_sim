# Plan: escenario G realista (máquinas reales, tiempo real y unidades físicas)

> **Estado: hecho (30 de noviembre de 2026).** Decisiones de Joel en §8; resultados en `docs/resultados_g_real.md`. Va antes de M2 en la hoja de ruta (`docs/plan_terreno.md`). Nada de A–F ni de las variantes de G que ya existen cambia: todo entra en un escenario nuevo, `escenario_g_real`, y detrás de secciones opcionales de la configuración.

## 1. Objetivo y «listo cuando»

**Problema.** G ya usa la forma, los caminos y el relieve reales de El Pueblito, pero las máquinas no son reales:
- todos los agentes avanzan **una celda por tick** (tick de ~7.2 s), así que el carro va a 6 km/h, igual que la cosechadora trillando, cuando en el campo va a 10–15 km/h;
- el grano, las capacidades y las tasas están en «unidades del simulador» (1 unidad ≈ 65 kg);
- el combustible es ficticio (tanques de 100 000 y consumo «por celda»);
- los números del escenario no dicen de dónde salen.

Para quien lee los resultados, «1897 ticks y 340 de ocio» no responde «¿cuántas horas tarda la cosecha y cuántos litros gasta?».

**Objetivo.** Un escenario G en el que cada máquina tiene los atributos de su contraparte real, cada número lleva su fuente o su supuesto explícito y los resultados salen en horas, toneladas, litros y hectáreas por hora.

**Listo cuando:**
1. `python -m harvest_sim.cli config/escenario_g_real.json --estrategia anticipada_plus` termina, valida, y su resumen dice cuántas horas tardó, cuántas t se cosecharon, cuántos L gastó cada máquina y a cuántas ha/h trabajó cada cosechadora.
2. En el trace se ve que el carro vacío avanza ~2.5 veces más rápido que la cosechadora trillando, y el validador lo comprueba (regla nueva R15: nadie avanza más rápido que su velocidad declarada).
3. Las pruebas de contraste pasan:
   - la tolva se llena en 5–15 min;
   - la cosechadora descarga en 60–90 s;
   - el carro recibe 3–4 tolvas;
   - cada cosechadora trabaja a 3–8 ha/h.
4. En Unity, la corrida se ve con el reloj en hh:mm:ss, las cargas en toneladas y el movimiento continuo, sin «avanzar y frenar».
5. A–F, G, G con hileras y G en marcha dan exactamente lo mismo que hoy (`test_regresion.py` y `test_regresion_g.py`).

## 2. Estado inicial (medido el 30 de noviembre de 2026)

**G en unidades reales hoy** (de `docs/especificacion_terreno.md` §12 y de corridas):

| Magnitud | Valor hoy | Comentario |
|---|---|---|
| Campo | 1772 celdas de 12 × 12 m = 25.5 ha | Del KML |
| Grano | 1772 unidades ≈ 115 t (4.5 t/ha, uniforme) | Supuesto, sin fuente puntual |
| Tick | ~7.2 s (una celda a 6 km/h) | Implícito: no está en el trace |
| Tolva | 120 unidades ≈ 7.8 t; se llena en ~14 min | Cercano a la S7 700 (10.6 m³ ≈ 7.6 t) |
| Carro | 360 unidades ≈ 23 t | Un Kinze 1121 lleva ~28 t |
| Descarga de la tolva | 12/tick → 120 en 10 ticks ≈ 72 s | Consistente con 150 L/s |
| Velocidades | **Todas: 1 celda/tick ≈ 6 km/h** | `config.maquinas` declara el carro a 10 km/h, pero solo se usa en los giros |
| Combustible | Tanques de 100 000, consumo 2.0/1.0 «por celda» + 0.5 «por tick» | Ficticio: nunca recarga |
| Duración | celdas 2.9 h; hileras 3.9 h; en marcha 3.8 h (`anticipada_plus`) | ticks × 7.2 s |

**Brechas:**

| Pieza | Hoy | Falta |
|---|---|---|
| Datos de máquinas | Números sueltos en el JSON y en `MAQUINAS_POR_DEFECTO` | Una ficha por máquina con fuente o supuesto en cada dato |
| Tiempo | Tick implícito, igual para todos | `segundos_por_tick` explícito y ticks por celda según máquina y estado |
| Movimiento | `rutas.bfs_tiempo` y `astar_rumbo_tiempo`: un paso = un tick; `HORIZONTE = 10` ticks | Pasos de k ticks y horizonte en segundos |
| Grano | Unidades abstractas enteras | kg enteros; rendimiento por celda con variación espacial |
| Combustible | Por celda, tanques ficticios | Litros por tiempo y carga del motor (ASABE D497), tanques reales |
| Trace | 2.2–2.4 sin unidades ni reloj | `segundos_por_tick`, `unidad_grano` y las fichas de las máquinas |
| Métricas | En ticks y unidades | También h, t, L y ha/h |
| Unity | Interpola tick a tick (`WorldView.Interpolate`); reloj en ticks | Interpolar entre cambios de pose, reloj real, kg/t |

## 3. Investigación: cómo lo resolvió simcosecha y qué se adopta

El proyecto personal simcosecha (repo aparte, no se mezcla con este) ya resolvió los datos (`configs/escenario_base.yaml` y ADR-0003 de ese repo). Se adopta su **método**, no su código:

| Idea | Fuente en simcosecha | ¿Se adopta? |
|---|---|---|
| Cada número lleva `fuente` (cita y URL) o `supuesto` (por qué); el cargador rechaza los que no tengan ninguna | ADR-0003 | **Sí** |
| Valores escritos como en la ficha técnica (`"1100 bu"`, `"402 hp"`) y convertidos al cargar | ADR-0003 | **Sí**, con una tabla de conversiones propia (ver D2) |
| Fichas citadas: John Deere S7 700 (tolva de 10 600 L, descarga de 150 L/s, tanque de 950 L, 402 hp); Kinze 1121 (1100 bu, 550 bu/min) con John Deere 8R 410 (302 kW, tanque de 651 L, consumo medido por DLG); bushel de maíz de 56 lb (USDA) | `escenario_base.yaml` | **Sí**, con las mismas fuentes. Hay que volver a abrir cada URL antes de citarla (R0) |
| Velocidades: cosecha 6.5 km/h, traslado 12, carro vacío 15 y cargado 10; radio de giro de 7.5 m | Supuestos | **Sí**, como supuestos y ajustados a la rejilla de tiempo (D1) |
| Consumo con ASABE D497.7 (`0.22 + 0.096/X` L/kWh) y una prueba contra la medición DLG del 8R (±20 %) | ADR-0003 | **Sí** |
| Pruebas de contraste de orden de magnitud (llenado, descarga, tolvas por carro) | ADR-0003 | **Sí**, más ha/h |
| Tiempo continuo con `dt = 1 s` y posiciones en metros | Simulador propio | **No**: aquí el mundo es una cuadrícula con reservas; se aproxima con ticks cortos (D1) |
| Camión y centro de acopio a 20 km | Escenario base | **No**: no hace falta en este proyecto (decisión de Joel); la bodega del predio es el punto de entrega (D6) |
| Rendimiento de Sinaloa (10.3 t/ha, riego) | Encuesta OI | **No**: El Pueblito es temporal en Los Altos de Jalisco (~4.5 t/ha; se busca la cifra de SIAP para Teocaltiche en R0) |

## 4. Restricciones

- **Regresión:**
  - A–F con las métricas de v0.1 (`test_regresion.py`);
  - G, G con hileras y G en marcha idénticos (`test_regresion_g.py`).
  - Todo lo nuevo se activa solo con secciones nuevas de la configuración; sin ellas el código sigue el camino actual.
- **El contrato es el trace.** La versión nueva (2.5) solo agrega campos. Un Unity viejo rechaza 2.5, pero los traces 2.1–2.4 siguen igual.
- **Python es la única fuente de verdad.** Las velocidades, los tiempos y las conversiones se calculan en Python y van al trace; Unity no las deduce.
- **Datos externos:** cada valor lleva su fuente y su licencia. Las fichas técnicas se citan, no se copian.
- **Sin dependencias pesadas nuevas.** Las conversiones van con una tabla propia y el mapa de rendimiento con numpy (que ya está).
- **Cómputo:**
  - con ticks ~5 veces más cortos, una corrida de G puede pasar de ~11 s a ~1 min;
  - se mide en R2 antes de lanzar experimentos de 80 corridas;
  - `max_ticks` y los horizontes se expresan en segundos.

## 5. Diseño y decisiones

**D1. Ticks cortos con «ticks por celda» enteros, no varias celdas por tick.**
- `tiempo.segundos_por_tick = 1.44`. Con celdas de 12 m, una máquina a v km/h necesita `k = 12 / (v / 3.6) / 1.44 = 30 / v` ticks por celda.
- Las velocidades se ajustan a `30 / k` km/h:

  | Máquina y estado | Velocidad real | k | Velocidad en la simulación | Error |
  |---|---|---|---|---|
  | Carro vacío | 15 km/h | 2 | 15 km/h | 0 % |
  | Carro cargado | 10 km/h | 3 | 10 km/h | 0 % |
  | Cosechadora cosechando | 6–6.5 km/h | 5 | 6 km/h | ≤ 8 % |
  | Cosechadora en traslado | 12 km/h | 3 | 10 km/h | −17 % |
  | Cosechadora en la vuelta | 5 km/h | 6 | 5 km/h | 0 % |

- **Por qué no varias celdas por tick** (el tick de 7.2 s de siempre y el carro avanzando 2.5 celdas): rompe «un paso por tick» (R2), la detección de intercambios y las reservas de `rutas`, que suponen un vecino por tick.
- **Por qué no un tick aún más corto:** cada tick cuesta cómputo; con 1.44 s los errores ya son ≤ 8 %, salvo el traslado de la cosechadora (documentado y en el análisis de sensibilidad).
- **Por qué no tiempo continuo:** sería reescribir el mundo.

**D2. Ficha de máquinas con origen obligatorio y conversiones propias.**
- `config/maquinas/<modelo>.json`, con un valor por campo: `{"valor": "1100 bu", "fuente": "kinze-my2026"}` o `{"valor": "15 km/h", "supuesto": "..."}`.
- `config/fuentes.json` guarda la tabla de citas (cita, URL y fecha de consulta).
- `harvest_sim/unidades.py` convierte a SI: bu, lb, kg, t, L, m³, km/h, hp, kW, min y s. La densidad del maíz (56 lb/bu → 0.721 kg/L) también lleva su fuente.
- **Por qué no `pint`:** son unas 10 conversiones, y no vale una dependencia nueva en el CI. Si crecen, se cambia.

**D3. Grano en kg enteros.**
- 1 unidad = 1 kg: las capacidades y tasas siguen siendo `int`, así que `duracion_ticks` y las validaciones de hoy no cambian.
- Valores derivados de las fichas:
  - tolva S7 700: 10 600 L × 0.721 = 7 640 kg;
  - Kinze 1121: 1100 bu × 25.4 kg = 27 940 kg;
  - descarga de la tolva: 150 L/s × 0.721 × 1.44 s = 156 kg/tick;
  - descarga del carro: 550 bu/min × 25.4 / 60 × 1.44 = 335 kg/tick.
- **Rendimiento por celda** = media × área de la celda × (1 + variación espacial). La variación es un campo suavizado con semilla (ruido gaussiano filtrado con numpy) y CV 10 % (supuesto, como en simcosecha). Así las seeds varían por el campo y no solo por el ruido de los mensajes.
- **Por qué no `float`:** obligaría a cambiar todas las comparaciones de capacidad, y la conservación del grano dejaría de ser exacta.

**D4. Combustible por tiempo y estado (cambiado al implementar, ver `docs/decisiones.md`).**
- Litros por tick = L/h del estado × segundos_por_tick / 3600.
- **Carro:** las mediciones del DLG del 8R 410 (cargado 76.3 L/h, vacío 23.4 L/h).
- **Cosechadora:** potencia × carga del motor × consumo específico (supuesto de 240 g/kWh). Da 64.6 L/h cosechando y 34.5 L/h en traslado.
- **Ralentí:** 8 L/h. **Tanques:** 950 y 651 L.
- **No se usa ASABE D497:** no se pudo verificar la norma.

**D5. Movimiento con k ticks por celda.**
- `rutas.bfs_tiempo` y `rutas.astar_rumbo_tiempo` reciben `ticks_por_paso` (1 por defecto, el comportamiento de hoy).
- Moverse de c a c′ ocupa c durante k − 1 ticks más y llega a c′ en t + k. La reserva cubre la permanencia.
- La regla de no intercambiarse se revisa en el tick de llegada, igual que hoy.
- `HORIZONTE` pasa a segundos (72 s ≈ 50 ticks de 1.44 s).
- **Cada agente tiene un `k` según su estado** (carro vacío o cargado; cosechadora cosechando, en traslado o en la vuelta) y lo toma de la ficha.
- **Descarga en marcha:** el carro avanza en el mismo tick que la cosechadora (los dos con `k = 5`) para no desfasarse.

**D6. Sin camión ni acopio.** No hacen falta en el proyecto (decisión de Joel, 30 nov 2026). La bodega del predio es el punto de entrega del grano.

**D7. Trace 2.5.** Solo agrega campos a 2.4:
- `mundo.segundos_por_tick`;
- `mundo.unidad_grano = "kg"`;
- `config.maquinas_reales`: las fichas resueltas, con fuente o supuesto por dato;
- `config.fuentes`.

El validador agrega **R15**: entre dos cambios de celda de un agente pasan al menos `k` ticks, según su estado. Las métricas suman `tiempo_completacion_h`, `toneladas_cosechadas`, `litros_*` por agente y `ha_por_hora_*` por cosechadora; las de siempre se conservan.

**D8. Escenario nuevo** `config/escenario_g_real.json`:
- mismo mapa que G;
- 2 cosechadoras y 2 carros (ver la decisión abierta 2);
- `politica.movimiento = "hileras"` y `descarga_en_marcha` como bandera aparte (ver la decisión abierta 3);
- secciones `tiempo`, `maquinas_reales` y `combustible.modelo = "asabe"`;
- `max_ticks` en segundos (8 h de jornada).

## 6. Pasos

| Paso | Qué | Listo cuando |
|---|---|---|
| R0 ⚡ | Fichas con fuentes, conversiones y cargador | Cada valor tiene origen; las conversiones y los contrastes pasan |
| R1 ⚡ | Tiempo real: `segundos_por_tick` y `k` por máquina y estado | `k` sale de las fichas; A–F y G sin cambios |
| R2 | Movimiento con k ticks por celda (rutas, agentes y reservas) | G real termina sin colisiones; R15 en el validador; tiempo por corrida medido |
| R3 | Grano en kg y mapa de rendimiento con semilla | El grano se conserva; el total da ≈ 4.5 t/ha × 25.5 ha; las seeds varían |
| R4 | Combustible ASABE y tanques reales | 8R contra DLG ±20 %; los litros por hora salen en rangos de ficha |
| R5 | Trace 2.5, métricas en unidades reales, escenario y experimentos | El «listo cuando» 1–3 se cumple; experimento de 4 estrategias × 20 seeds |
| R6 | Unity: 2.5, reloj real, toneladas e interpolación entre cambios de pose | El «listo cuando» 4; EditMode y PlayMode en verde |
| R7 | Resultados, sensibilidad y documentación | `docs/resultados_g_real.md`; especificación y decisiones al día |

### R0 ⚡ Fichas con fuentes, conversiones y cargador
- **Qué y dónde:**
  - `config/fuentes.json`;
  - `config/maquinas/jd_s7_700.json`, `kinze_1121_jd_8r410.json`, `maiz_el_pueblito.json` (densidad y rendimiento medio);
  - `src/harvest_sim/unidades.py`;
  - `src/harvest_sim/fichas.py` (carga, valida el origen y convierte).
- **Cómo:**
  - volver a abrir cada URL de simcosecha y anotar la fecha de consulta;
  - buscar el rendimiento de maíz de temporal en Teocaltiche (SIAP, cierre agrícola) y citarlo; si no hay dato municipal, usar el distrital y decirlo;
  - validar el ancho del cabezal de 16 hileras (12.2 m) con una ficha.
- **Pruebas nuevas:**
  - un valor sin `fuente` ni `supuesto` falla;
  - una fuente inexistente falla;
  - cada conversión contra un valor calculado a mano;
  - contrastes analíticos desde las fichas: tolva llena en 5–15 min, descarga de 60–90 s y 3–4 tolvas por carro.
- **Se rompen:** ninguna (todo es nuevo).
- **Docs:** `docs/decisiones.md` (método de datos).
- **Riesgo:** una URL ya no existe → se usa la versión archivada (web.archive.org) o se marca el dato como supuesto.

### R1 ⚡ Tiempo real
- **Qué y dónde:**
  - sección opcional `tiempo` en `config.py`;
  - `Mundo.ticks_por_celda(agent_id, estado)`;
  - `max_ticks_s` y `horizonte_s`.
- **Cómo:**
  - `k = max(1, round(tamano_celda_m / (v_m_s × segundos_por_tick)))`, con v de la ficha según el estado;
  - sin la sección `tiempo`, `k = 1` siempre y `HORIZONTE = 10`.
- **Pruebas:**
  - la tabla de D1 sale exacta;
  - sin `tiempo`, `ticks_por_celda` da siempre 1;
  - `test_regresion.py` y `test_regresion_g.py` en verde.
- **Riesgo:** algún valor por defecto cambia la regresión → la regresión de G se corre en cada commit.

### R2 Movimiento con k ticks por celda
- **Qué y dónde:**
  - `rutas.py`: `bfs_tiempo`, `_bfs_tiempo` y `astar_rumbo_tiempo` con `ticks_por_paso`;
  - `carro.py` y `cosechadora.py`: avanzar solo cuando se cumple la permanencia;
  - `mundo.py`: reservas de la permanencia y `_vuelta_ticks` en segundos.
- **Cómo:**
  - la acción «moverse» va de (c, t) a (c′, t + k) si c está libre de reservas ajenas en t + 1 … t + k − 1 y c′ en t + k;
  - «esperar» sigue costando 1 tick;
  - en descarga en marcha, el carro mueve cuando la cosechadora movió en ese tick.
- **Pruebas nuevas:**
  - ruta con k = 3 en un pasillo: llega en 3 × pasos ticks y no atraviesa la reserva de otro;
  - intercambio con k distintos (carro con k = 2 contra cosechadora con k = 5);
  - G real termina con las 4 estrategias sin colisiones ni bloqueos;
  - el validador con R15 acepta G real y rechaza un trace manipulado con un salto rápido.
- **Se rompen:** ninguna si `ticks_por_paso = 1` reproduce el camino de hoy (se comprueba con las regresiones).
- **Medir:** tiempo por corrida de G real y memoria del A* con el horizonte en segundos.
- **Riesgos:**
  - atascos nuevos por permanencias largas: `verificar_terreno` con 80 corridas en cada cambio;
  - corridas lentas: si pasan de 2 min, se reduce el horizonte o se acepta un tick de 2.88 s (k = 1 para el carro vacío).

### R3 Grano en kg y mapa de rendimiento
- **Qué y dónde:**
  - `mundo.py`: rendimiento por celda desde `maiz_el_pueblito.json`, con el campo suavizado por seed;
  - capacidades y tasas desde las fichas.
- **Pruebas nuevas:**
  - el grano total coincide con media × área (±1 % por redondeo);
  - mismo seed, mismo mapa; seeds distintas dan CV ≈ 10 %;
  - conservación del grano (la regla de siempre) en G real.
- **Riesgo:** con tolvas de 7 640 kg y celdas de ~65 kg, el umbral de aviso es más fino. Ya es así hoy (120 unidades), así que no cambia la lógica.

### R4 Combustible ASABE
- **Qué y dónde:** `mundo.combustible_para` y el consumo por tick según el estado; sección `combustible.modelo`.
- **Pruebas nuevas:**
  - el 8R en carga pesada contra el DLG (±20 %);
  - la S7 cosechando da de 50 a 100 L/h (supuesto de orden de magnitud);
  - con el modelo `"por_celda"`, A–F y G sin cambios.
- **Riesgo:** el ralentí con la fórmula de ASABE no sirve (supone acelerador a fondo) → 8 L/h fijo como supuesto, igual que en simcosecha.

### R5 Trace 2.5, métricas, escenario y experimentos
- **Qué y dónde:**
  - `datos/formato.py` (2.5), validador (R15) y `metricas.py` (unidades reales);
  - `config/escenario_g_real.json`;
  - `config/experimentos/g_real_estrategias.json` (4 estrategias × 20 seeds);
  - `g_real_sensibilidad.json`: velocidades ±20 % y rendimiento de 3 a 6 t/ha.
  - `num_cosechadoras` y `num_carros` deben poder barrerse (de 1 a 3), porque RF (recomendación de flota por ganancia neta, la prioridad siguiente) se monta sobre este escenario.
- **Pruebas:**
  - 2.5 valida; un 2.5 sin `segundos_por_tick` falla;
  - las métricas en horas son iguales a ticks × s/tick / 3600;
  - el escenario cumple el «listo cuando» 1–3.
- **Docs:** `docs/especificacion_terreno.md` (sección nueva «G realista»).

### R6 Unity
- **Qué y dónde:**
  - `TraceLoader` (2.5);
  - `VehicleMotion` / `WorldView.Interpolate`: interpolar entre el tick de la última pose y el del siguiente cambio de pose, no solo entre t y t + 1;
  - HUD: reloj hh:mm:ss, cargas en t y litros;
  - velocidades de reproducción más altas (64 y 128 ticks/s), porque hay ~5 veces más ticks;
  - traces exportados en `Assets/Data/Traces/g_real/`.
- **Pruebas:**
  - EditMode: el cargador acepta 2.5;
  - una pose que cambia cada 5 ticks se interpola de forma continua;
  - el reloj con `segundos_por_tick`;
  - PlayMode en verde y una captura.
- **Riesgo:** buscar el siguiente cambio de pose en cada cuadro → precalcularlo al cargar el trace.

### R7 Resultados y documentación
- `docs/resultados_g_real.md`:
  - G contra G real en horas, ocio, ha/h y litros;
  - qué estrategia conviene con máquinas reales;
  - sensibilidad a los supuestos.
- `docs/decisiones.md` (D1–D7), README, `estado_y_pendientes.md` y la hoja de ruta.

## 7. Riesgos globales

| Riesgo | Mitigación |
|---|---|
| Se rompe la regresión de A–F o G | Todo detrás de secciones nuevas; las dos regresiones en cada commit |
| Corridas 5 veces más lentas | Medir en R2; horizonte en segundos ajustable; plan B con tick de 2.88 s |
| Atascos con permanencias de k ticks | `verificar_terreno` (80 corridas) en R2, R3 y R5; prueba de intercambio con k distintos |
| Fuentes caídas o datos de otra región | Versión archivada; los supuestos quedan a la vista y entran al análisis de sensibilidad |
| Resultados publicados de G | No se reescriben: G real se reporta aparte |
| RF necesita que el tiempo cueste | R5 reporta días de jornada, además de horas; los costos y la pérdida por día entran en RF con sus fuentes |
| Tablas de M1 | No sirven para G real (otra dinámica). `qlearning` y `sarsa` no se ofrecen ahí hasta reentrenar (el servidor ya los oculta si no hay tabla) |
| Unity viejo | Rechaza 2.5 con un mensaje claro; 2.1–2.4 siguen igual |

## 8. Decisiones (tomadas por Joel el 30 de noviembre de 2026)

1. **Máquinas:** John Deere S7 700 + Kinze 1121 con 8R 410, con las fuentes ya citadas.
2. **Flota:** 2 cosechadoras + 2 carros por ahora. La cantidad correcta la tiene que **recomendar la simulación según la ganancia neta**: es la prioridad siguiente, RF, en `docs/plan_terreno.md`. Por eso R5 deja la flota barrible.
3. **Movimiento:** hileras, con la descarga en marcha como bandera que se compara.
4. **Camión y acopio:** fuera del proyecto; no hacen falta.
5. **Tick:** 1.44 s.

## 9. Verificación y seguimiento

**Verificación final:**
- [ ] El «listo cuando» 1–5 de la sección 1.
- [ ] `pytest` completo en verde, con `test_regresion.py` y `test_regresion_g.py` sin regenerar.
- [ ] `verificar_terreno` en G real: 4 estrategias × 20 seeds sin colisiones, bloqueos ni violaciones de R12, R13, R14 o R15.
- [ ] Cada valor de `config/maquinas/` tiene origen y cada fuente tiene URL y fecha de consulta.
- [ ] Unity: EditMode y PlayMode en verde y una captura de G real.

**Seguimiento:** se actualiza la tabla de pasos de esta sección con el PR de cada uno y se anota en `docs/planes/bitacora.md`.

| Paso | Estado | PR |
|---|---|---|
| R0–R1 | Hecho | #48 |
| R2 | Hecho (R15 en `verificar_terreno`, no en el validador; `real` exige hileras) | #49 |
| R3–R5 | Hecho (sin ASABE: DLG medido y supuesto para la cosechadora; trace 2.5; métricas en h, t, L y ha/h) | #50 |
| R6 | Hecho (`CellSpans`, reloj, toneladas; EditMode 90/90, PlayMode 13/13) | Unity #14 |
| R7 | Hecho (resultados, sensibilidad; atasco de la descarga en marcha corregido) | PR de R7 |

## 10. Revisión del plan

**Vuelta 1, incoherencias:**
- **Ancho del cabezal.** El borrador tomaba el cabezal de 12 hileras de simcosecha (9.1 m), pero la celda de G mide 12 m (16 hileras). Se queda en 16 hileras para no cambiar el mapa, y R0 valida esa ficha.
- **Velocidad de la cosechadora.** simcosecha usa 6.5 km/h; con la rejilla de D1 queda en 6 km/h. Se documenta el error (8 %).
- **Rendimiento.** El borrador copiaba el de Sinaloa (10.3 t/ha, riego); El Pueblito es temporal. Se usa ~4.5 t/ha con fuente de SIAP (R0).

**Vuelta 2, huecos:**
- **Horizonte.** No se escalaba: con ticks de 1.44 s, los 10 ticks de `HORIZONTE` serían 14 s. Ahora va en segundos (D5).
- **Descarga en marcha.** Con k = 5 en los dos, el carro podía mover un tick antes o después de la cosechadora y perder el costado. Ahora se mueven en el mismo tick (D5).
- **Interpolación de Unity.** Tick a tick, se vería «avanzar y frenar» (R6).
- **M1.** Las tablas no valen para G real; quedó en riesgos.

**Vuelta 3, a mano:**
- **Tolva.** Con 7 640 kg y celdas de ~65 kg, se llena en ~117 celdas × 7.2 s ≈ 14 min (dentro de 5–15) y se descarga en ⌈7 640 / 156⌉ = 49 ticks ≈ 71 s (dentro de 60–90). El carro de 27 940 kg recibe 3.66 tolvas (dentro de 3–4) y descarga en la bodega en ⌈27 940 / 335⌉ = 84 ticks ≈ 2 min.
- **Intercambio.** Carro cargado (k = 3) de c2 a c1 y cosechadora en traslado (k = 3) de c1 a c2, saliendo los dos en t: los dos llegarían en t + 3. La regla de intercambio se revisa en el tick de llegada, así que el segundo en planear ve la reserva del primero en (c1, t + 1 … t + 2) y espera. No hay bucle.
- **Horizonte y cómputo.** 72 s ≈ 50 ticks: los estados del A* con rumbo crecen ×5; se mide en R2 (riesgo ya listado).

**Supuestos verificados en el código:**
- `bfs_tiempo` tiene `permanencia` y `horizonte` como parámetros (`rutas.py:190`).
- `HORIZONTE = 10` es global (`rutas.py:24`).
- `duracion_ticks` exige enteros (`mundo.py:721`).
- `MAQUINAS_POR_DEFECTO` declara el carro a 10 km/h, pero solo se usa en `_vuelta_ticks` (`mundo.py:307`).
- `WorldView.Interpolate` interpola entre t y t + 1 (`WorldView.cs:104`).
- El estado de M1 usa fracciones de la tolva (`aprendizaje.estado_de`), así que la tabla no depende de las unidades, pero sí de la dinámica.
- G: 1772 celdas = 25.5 ha y 115 t, medido.
