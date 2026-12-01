# Plan: costos, ganancia y recomendación de flota para el dueño de la cosecha

> **Estado (1 de diciembre de 2026): F1–F9 hechos; plan completo.** F4: `datos/finanzas.py`, con cobro por hora por defecto. F5: `tools/recomendar_flota.py`. Con Joel se decidió que el tiempo cuenta como **plazo**: una flota que no termina en los días disponibles no es opción (`--plazo-dias`; `docs/decisiones.md`, 2026-12-01). F6: el servidor recibe el campo, la flota y el plazo, y corre la recomendación en segundo plano. F7: `viz/dashboard_finanzas.py` y `/dashboard/{id}`. F8: panel «Campo nuevo» en Unity (harvest-simu-visualization #15). F9: `docs/resultados_finanzas.md`, especificación (§16) y README. **Plan completo.** F1 en harvest_sim #53. F2 (#54): rutas más rápidas, tres atascos de carros corregidos y la decisión de usar s = 3 seeds y hasta 4 candidatas. F3: ficha de precios `config/precios/mexico_2026.json` con fuentes (`docs/decisiones.md`, 2026-12-01). Plan escrito el 30 de noviembre de 2026. Es la prioridad RF de la hoja de ruta (`docs/plan_terreno.md`) y se monta sobre G realista (`docs/planes/plan_g_realista.md`). A–F y las variantes de G que ya existen no cambian.

## 1. Objetivo y «listo cuando»

**Problema.** La simulación ya dice cuánto tarda la cosecha, cuántas toneladas entrega y cuánto diésel gasta, pero no lo que el dueño necesita para decidir:
- cuánto le cuesta y cuánto le deja la cosecha;
- **cuántas cosechadoras y carros le conviene rentar** para su campo, pesando el dinero y el tiempo.

Además, solo hay un campo (El Pueblito, 25.5 ha). Con ese tamaño cualquier flota termina en un día, así que la elección de flota no se puede estudiar.

**Usuario.** El dueño o administrador de un campo de maíz en México que **renta** las máquinas (cosechadora con operador y tractor con carro con operador) y decide cuántas rentar.

**Objetivo.**
1. El usuario crea en Unity un campo rectangular con sus medidas y la simulación se genera al momento.
2. El usuario elige la flota y la ve trabajar, o pide una **recomendación de flota**.
3. El resultado pasa a un **dashboard** con los indicadores económicos y la comparación de flotas.

El tiempo se convierte en dinero (renta por día y grano perdido por cada día de retraso), así que la recomendación es la flota de **mayor ganancia neta**, con la tabla de costo y días de cada opción.

**Listo cuando:**
1. **Crear y ver un campo.** En Unity, «Campo nuevo»: 1 000 × 1 000 m (100 ha), 2 cosechadoras + 2 carros, **Simular**. La corrida se ve en 3D con su reloj y sus toneladas, y «Ver en el dashboard» abre una página con, al menos:
   - días de cosecha;
   - costo total, costo por hectárea y por tonelada;
   - ingreso y ganancia neta;
   - grano perdido por retraso, en toneladas y en pesos;
   - diésel, en litros y en pesos;
   - ocio y uso de cada máquina.
2. **Recomendar.** «Recomendar flota» para ese campo muestra el avance y luego la flota recomendada, con:
   - su ganancia neta media ± IC 95 %;
   - la diferencia contra la siguiente;
   - la tabla de todas las flotas probadas (costo, días y ganancia);
   - cuánto cambia la recomendación si cambian los precios.
3. **Datos con origen.** Cada precio y cada parámetro económico tiene fuente o supuesto, como las fichas de las máquinas.
4. **Sin regresiones.** `test_regresion.py` y `test_regresion_g.py` sin cambios.

## 2. Estado inicial (medido el 30 de noviembre de 2026)

| Pieza | Hoy | Falta |
|---|---|---|
| Campo | Solo El Pueblito (KML, 25.5 ha); el mapa es un archivo (`config.mapa` = ruta) | Generar un campo rectangular al momento (mapa en memoria) |
| Reparto entre cosechadoras | `Mundo._calcular_zonas`: lotes completos y, si sobran cosechadoras, parte el lote más grande **a la mitad**, una y otra vez | Partir en m bandas iguales: con 3 cosechadoras en un rectángulo hoy queda 50/25/25 y la que lleva 50 % marca el tiempo |
| Tiempo | Horas continuas (G realista, `tiempo_completacion_h`) | Jornada por día y días de cosecha |
| Dinero | Costo J con pesos abstractos (`datos/metricas.costo_j`) | Costos e ingresos en pesos, con precios con fuente |
| Recomendación | — | Barrido de flotas, ganancia neta con IC y sensibilidad |
| Servidor | `POST /api/simulaciones` acepta una config completa; síncrono | Campo generado, recomendación en segundo plano con avance, página del dashboard |
| Unity | Selector de escenario, estrategia y semilla (`HarvestHudBuilder`, `TraceClient`) | Panel «Campo nuevo», flota, «Recomendar» con avance, abrir el dashboard |
| Dashboard | `viz/dashboard.py`: HTML estático a partir de carpetas de `runs/` | Página económica y de flota por simulación o recomendación |

**Línea base de tiempo de cálculo:** G realista (25.5 ha, 1772 celdas) tarda unos 50 s por corrida. Un campo de 100 ha tiene unas 7 000 celdas. El tiempo por corrida a 50, 100 y 200 ha se mide en F2, antes de diseñar la recomendación interactiva.

## 3. Investigación pendiente (con fuentes, en F3)

| Dato | Para qué | Dónde buscar | Si no se encuentra |
|---|---|---|---|
| Límite de la pequeña propiedad agrícola | Tamaño máximo del campo | Ley Agraria, art. 117 (se recuerda: 100 ha de riego o 200 de temporal; **verificar**) | Supuesto de 200 ha, documentado |
| Superficie promedio por unidad de producción de maíz | Valor por defecto del campo | INEGI, Censo Agropecuario 2022 | Supuesto, documentado |
| Renta de cosechadora con operador (por día o por ha) | Costo principal | Publicaciones de FIRA, SIAP, SADER, asociaciones de maquileros | Supuesto con rango para la sensibilidad |
| Renta de tractor con carro de grano con operador | Costo | Igual | Igual |
| Precio del diésel | Costo | Profeco (en el proyecto personal se citó 26.97 MXN/L al 13 nov 2026) | Igual |
| Precio del maíz al productor | Ingreso | SIAP, precio medio rural de Jalisco; precio de garantía si aplica | Igual |
| Pérdida de grano por día de retraso en la cosecha | Costo del tiempo | Literatura agronómica (desgrane, acame y humedad después de la madurez) | Supuesto (orden de 0.5–1 % por día), en la sensibilidad |
| Jornada de cosecha (h/día) | Días de cosecha | Práctica común | Supuesto de 10 h/día |

**Regla:** como en R0, una fuente que no se pudo reabrir se marca `verificada: false` y lleva la razón. Un supuesto lleva su porqué y entra al análisis de sensibilidad.

## 4. Restricciones

- **Regresión:** todo lo nuevo se activa solo con secciones nuevas (`campo`, `finanzas`) o en herramientas aparte. Con `real` y 2 cosechadoras en El Pueblito no hay que partir lotes (919 y 853 celdas), así que el reparto balanceado no cambia G real; se comprueba con su verificación.
- **El trace sigue siendo el contrato.** Lo económico se calcula **desde el trace** y la ficha de precios, fuera de la simulación: el dinero no cambia lo que hacen las máquinas.
- **Unity solo dibuja y pide.** Las cuentas y la recomendación las hace Python (servidor).
- **Tamaño de los traces:** El Pueblito pesa 2.5 MB; 200 ha, del orden de 20 MB. Hay que medir la carga en Unity (F7).
- **Cómputo:** la recomendación tiene que caber en minutos, no en horas (decisión en F2).

## 5. Diseño y decisiones

**D1. Campo rectangular generado (`campo` en la configuración, en lugar de `mapa`).**
- `{"campo": {"largo_m": 1000, "ancho_m": 1000}}` genera en memoria un mapa con el formato de `config/mapas/*.json`:
  - un lote rectangular con las hileras a lo largo del lado largo;
  - un camino perimetral;
  - la bodega y las bases en un patio junto a una esquina;
  - `geo` (formas del lote y del camino) para que Unity lo dibuje;
  - sin relieve (`altura_m` ausente).
- El nombre del escenario dice las medidas (`campo_1000x1000`).
- Límites: de 1 ha hasta el máximo legal verificado (F3).
- **Por qué un rectángulo y no un polígono dibujado:** es lo que pidió Joel, y cubre el caso del dueño que sabe sus hectáreas. El generador queda listo para recibir formas después.

**D2. Reparto balanceado en m bandas iguales.**
- Si hay que partir un lote, se parte en tantas bandas de filas como cosechadoras le toquen, del mismo número de celdas (±1 fila).
- Con varios lotes desiguales (El Pueblito con 3 cosechadoras), se parte el lote que deja la mayor carga, hasta que la mayor carga sea ≤ 1.15 × la media.
- **Solo con `real`:** sin ella sigue el reparto de siempre, así que la regresión de G no cambia.
- **Por qué no mitades sucesivas:** con 3 cosechadoras dan 50/25/25, y una sola cosechadora marca el tiempo.

**D3. Días de cosecha a partir de las horas simuladas.**
- `días = ceil(horas de cosecha / jornada)`, con una jornada de 10 h (supuesto, ajustable).
- Las toneladas cosechadas cada día salen de los eventos `CELDA_COSECHADA` del trace, agrupados por jornada: el tick t cae en el día `floor(t · dt / (jornada · 3600))`.
- **Por qué no detener la simulación cada noche:** el resultado económico depende sobre todo de cuántos días y qué grano queda para cada día. Detener y reanudar las máquinas cambiaría mucho el simulador para un efecto pequeño (el traslado de ida y vuelta al patio cada día). Queda como limitación documentada.

**D4. Módulo económico (`datos/finanzas.py`) y ficha de precios (`config/precios/*.json`).**
- La ficha de precios tiene el mismo formato de origen que las fichas de las máquinas: `valor` y `fuente` o `supuesto`. Reutiliza el cargador de `fichas.py` con un tipo nuevo, `"precios"`.
- **Costos de la cosecha** de una corrida:
  - renta de cosechadoras: n × días × renta diaria con operador;
  - renta de carros: n × días × renta diaria;
  - diésel: litros × precio, si la renta no lo incluye (parámetro `renta_incluye_diesel`);
  - grano perdido por retraso: Σ_d toneladas cosechadas el día d × p × d, con p la pérdida diaria (el día 0 no pierde).
- **Ingreso** = (toneladas entregadas − perdidas) × precio del maíz.
- **Ganancia neta de la cosecha** = ingreso − costos de la cosecha.
  - Si se da un costo de producción por hectárea, también la **utilidad del ciclo** (le resta ese costo). Es igual para todas las flotas, así que no cambia la recomendación, pero el dueño la necesita.
- **Indicadores:**
  - por hectárea y por tonelada: costo, ganancia y margen;
  - punto de equilibrio en t/ha;
  - días de cosecha y ha/día;
  - pérdidas en t y en $;
  - diésel en L, L/ha y $;
  - ocio y uso de cada máquina.
- **Por qué fuera de la simulación:** el trace es la única fuente de verdad, y así los precios se pueden cambiar sin volver a simular (la sensibilidad a precios es gratis).

**D5. Recomendación de flota (`datos/flota.py`, `tools/recomendar_flota.py`).**
- **Candidatas:** de 1 a `max_cosechadoras` y de 1 a `max_carros`, filtradas por una estimación rápida que se calcula antes de simular:
  - ritmo de cada cosechadora (ha/h de la ficha y eficiencia medida);
  - ciclo del carro (ir, recibir, descargar y volver, con las velocidades y tasas de las fichas);
  - carros que necesita cada cosechadora para no esperar.

  Se descartan las flotas que tardarían más de N días o que tienen carros de sobra (más de los que la estimación dice + 1).
- **Simulación:** cada candidata con `anticipada_plus` y s seeds. Se recomienda la de **mayor ganancia neta media**, con su IC 95 % y la diferencia pareada contra la siguiente (mismas seeds).
- **Sensibilidad a precios sin volver a simular:** se recalculan las cuentas con cada precio ±20 % y se reporta si cambia la recomendación.
- **Por qué no simular todas las combinaciones:** con 100–200 ha cada corrida tarda minutos (se confirma en F2). La estimación rápida deja 4–6 candidatas en lugar de 16.

**D6. Servidor.**
- `POST /api/simulaciones` acepta `campo` (D1) y devuelve el trace, como hoy.
- **Nuevo** `POST /api/recomendaciones` devuelve un id y corre en segundo plano con procesos; `GET /api/recomendaciones/{id}` da el avance (corridas hechas de cuántas) y, al terminar, el resultado.
- **Nuevo** `GET /dashboard/{id}` sirve la página económica de una simulación o de una recomendación.

**D7. Dashboard.**
- Una página HTML por simulación o recomendación, hecha por `viz/dashboard_finanzas.py` con el mismo estilo de `viz/dashboard.py` y las gráficas incrustadas, para que se pueda compartir sola. Contenido:
  - indicadores clave arriba;
  - desglose de costos;
  - en una recomendación, la tabla de flotas, la gráfica costo–días y la sensibilidad;
  - las fuentes y los supuestos de cada precio.
- **Por qué una página servida y no dentro de Unity:** es lo que pidió Joel (se elige en Unity y se pasa al dashboard), y las tablas y gráficas se leen mejor en el navegador.

**D8. Unity.**
- **Panel «Campo nuevo»:** largo y ancho en m, con las hectáreas calculadas a la vista y límites; cosechadoras y carros; rendimiento (t/ha) y precio del maíz opcionales, con su valor por defecto.
- **Botones:**
  - **Simular:** pide la corrida y la reproduce, como hoy.
  - **Recomendar flota:** muestra el avance; al terminar ofrece reproducir la flota recomendada.
  - **Ver en el dashboard:** `Application.OpenURL`.
- Unity no calcula nada económico.

## 6. Pasos

| Paso | Qué | Listo cuando |
|---|---|---|
| F1 ⚡ | Campo rectangular generado (`campo`) y reparto balanceado (`real`) | Un campo de 100 ha simula, valida y respeta R12–R15; 3 cosechadoras en un rectángulo con cargas ±1 fila |
| F2 ⚡ | Medir el tiempo de cálculo por área y flota; decidir el modo de la recomendación | Tabla de segundos por corrida a 10, 50, 100 y 200 ha con 1+1 y 2+2 |
| F3 ⚡ | Ficha de precios con fuentes (investigación) | `config/precios/mexico_2026.json` carga; cada dato con origen |
| F4 | `datos/finanzas.py`: costos, ingreso, ganancia e indicadores desde el trace | Pruebas con cuentas a mano; G real y un campo de 100 ha dan valores en rangos plausibles |
| F5 | Recomendación de flota (estimación rápida, simulación de candidatas, IC y sensibilidad) | `tools/recomendar_flota.py` para 100 ha termina en el tiempo de F2 y recomienda con IC |
| F6 | Servidor: `campo`, recomendaciones en segundo plano con avance y `/dashboard/{id}` | Pruebas del servidor; recomendación de punta a punta por HTTP |
| F7 | Dashboard económico y de flota | La página muestra el «listo cuando» 1 y 2; se abre sin servidor (HTML con todo incrustado) |
| F8 | Unity: panel «Campo nuevo», recomendar con avance y abrir el dashboard | El «listo cuando» 1 y 2 desde Unity; EditMode y PlayMode en verde; captura |
| F9 | Resultados y documentación | `docs/resultados_finanzas.md` (flota por tamaño de campo, sensibilidad); especificación, README y decisiones |

### F1 ⚡ Campo rectangular y reparto balanceado
- **Dónde:**
  - `src/harvest_sim/mapa/rectangulo.py`: `mapa_rectangular(largo_m, ancho_m, tamano_celda_m=12)`, que devuelve el dict del mapa;
  - `config.py`: sección `campo`, que no puede ir junto con `mapa`;
  - `mundo._calcular_zonas`: bandas balanceadas con `real`.
- **Cómo:**
  - las celdas del lote son las que caben en largo × ancho;
  - una fila de camino alrededor, con conexión al patio;
  - bodega y bases en el patio, a 1 celda del camino;
  - `lotes = {"A": [...]}`;
  - `geo.formas` con el rectángulo y el camino en metros de la cuadrícula.
- **Pruebas nuevas:**
  - el área simulada es ±1 % de largo × ancho;
  - la red de caminos es conexa y llega a la bodega;
  - 100 ha con 2+2 termina, valida y cumple R12–R15;
  - 3 cosechadoras en un rectángulo con cargas que difieren ≤ 1 fila;
  - El Pueblito con 3 cosechadoras ahora tarda menos que con 2;
  - el campo y el mapa juntos fallan.
- **Se rompen:** ninguna; el reparto nuevo solo actúa con `real`.
- **Riesgos:**
  - un campo muy angosto (un ancho de 2 celdas) puede no dejar cabecera para las vueltas: ancho mínimo de 5 celdas (60 m) con mensaje claro;
  - la rejilla de caminos puede dejar islas: la prueba de conexidad lo detecta.

### F2 ⚡ Medir y decidir el modo de la recomendación
- Medir el tiempo por corrida a 10, 50, 100 y 200 ha con 1+1 y 2+2.
- **Decisión** (regla escrita aquí para no redecidir):
  - si 100 ha con 2+2 tarda ≤ 2 min: s = 5 seeds y hasta 6 candidatas;
  - si tarda entre 2 y 6 min: s = 3 y hasta 4 candidatas;
  - si tarda más: perfilar como en R2 y, si no alcanza, adelantar M12 (Rust) para el A* con rumbo.
- **Listo cuando:** la tabla y la decisión están en la bitácora y en `docs/decisiones.md`.

### F3 ⚡ Ficha de precios
- **Dónde:** `config/precios/mexico_2026.json` (`tipo: "precios"`), con fuentes nuevas en `config/fuentes.json`.
- **Campos:**
  - `renta_cosechadora_dia`;
  - `renta_carro_dia`;
  - `renta_incluye_diesel` (sí o no);
  - `precio_diesel`;
  - `precio_maiz`;
  - `perdida_por_dia` (% del grano por día de retraso);
  - `jornada` (h/día);
  - `costo_produccion_ha` (opcional);
  - `limite_ha` y `ha_por_defecto`.
- **Cómo:** la investigación de la sección 3, con la misma regla de verificación de R0.
- **Pruebas:** la ficha carga; cada dato tiene origen; las conversiones (MXN/día, MXN/L, MXN/t, %/día, h/día).

### F4 `datos/finanzas.py`
- **Funciones:**
  - `economia(trace, precios, flota) -> dict`, con los indicadores de D4;
  - `toneladas_por_dia(trace, jornada_h)`.
- **Pruebas:**
  - un trace pequeño con cuentas hechas a mano (2 días, 2 máquinas): renta, diésel, pérdidas por día, ingreso y ganancia;
  - el día 0 no pierde grano;
  - sin `segundos_por_tick` falla con un mensaje claro;
  - con la renta que incluye el diésel, el diésel no se cobra dos veces.
- **Docs:** decisiones (fórmulas).

### F5 Recomendación de flota
- **Dónde:** `datos/flota.py` (estimación rápida, candidatas y ranking) y `tools/recomendar_flota.py` (línea de comandos con avance).
- **Pruebas:**
  - la estimación rápida contra la simulación en G real y en 100 ha (error de días ≤ 1);
  - el ranking con trazas sintéticas (gana la de mayor ganancia);
  - el IC pareado;
  - la sensibilidad: un precio que cambia la recomendación se reporta.
- **Riesgos:**
  - la estimación rápida descarta una flota que habría ganado: se incluye siempre la vecina de la mejor estimada (±1 carro, ±1 cosechadora);
  - el empate dentro del IC: se recomienda la más barata y se dice que la diferencia no es significativa.

### F6 Servidor
- **Dónde:** `servidor.py`.
  - `campo` en `POST /api/simulaciones`;
  - `POST /api/recomendaciones` y `GET /api/recomendaciones/{id}`, con un `ProcessPoolExecutor` y el estado en memoria;
  - `GET /dashboard/{id}`;
  - `GET /api/campos/limites` (mínimo, máximo y valor por defecto, para Unity).
- **Pruebas:** `test_servidor.py` con un campo pequeño (10 ha): crear, avanzar, terminar y la página.
- **Riesgo:** recomendaciones simultáneas saturan la máquina: una a la vez, y las demás esperan en fila con su posición.

### F7 Dashboard
- **Dónde:** `viz/dashboard_finanzas.py`, que reutiliza el estilo y los ayudantes de `viz/dashboard.py`.
- **Pruebas:** la página se genera sin ventana y contiene los indicadores y la tabla; las gráficas van incrustadas.

### F8 Unity
- **Dónde:** `HarvestHudBuilder` (panel), `SimulationHUD` (campos, botones y avance) y `TraceClient` (las rutas nuevas).
- **Pruebas:**
  - EditMode: armar la petición con el campo, leer el avance y el resultado, límites de los campos;
  - PlayMode: el panel aparece y valida;
  - medir la carga de un trace de 200 ha.
- **Riesgo:** traces de 20 MB lentos en Unity → medir; si hace falta, el servidor manda el trace comprimido (gzip), o Unity carga por partes.

### F9 Resultados y documentación
- `docs/resultados_finanzas.md`:
  - flota recomendada para 25, 50, 100 y 200 ha;
  - cuánto gana o pierde el dueño con cada flota;
  - qué supuestos mueven la recomendación.
- `docs/especificacion_terreno.md` (campo generado y finanzas), README, `estado_y_pendientes.md` y decisiones.

## 7. Riesgos globales

| Riesgo | Mitigación |
|---|---|
| Regresión de A–F y G | Todo nuevo detrás de `campo`, `real` o herramientas aparte; las dos regresiones en cada commit |
| Corridas lentas para 100–200 ha | F2 mide y decide; estimación rápida para filtrar candidatas; plan B: M12 (Rust) |
| Atascos nuevos en campos grandes o angostos | `verificar_terreno` adaptado para campos generados; ancho mínimo |
| Precios sin fuente verificable | La regla de R0 (`verificada: false` con razón) y la sensibilidad para ver si la recomendación depende de ese dato |
| La aproximación de días (sin detener las máquinas cada noche) | Documentada; mismo efecto para todas las flotas, así que afecta poco al ranking |
| La pérdida por día es un supuesto clave | Sensibilidad explícita: con qué pérdida diaria cambia la flota recomendada |
| Traces grandes en Unity | Medir en F8; compresión o carga por partes |

## 8. Decisiones abiertas

Ninguna bloquea el inicio. Joel ya decidió (30 nov 2026):
- máquinas rentadas;
- el campo lo crea el usuario en Unity y la simulación se genera;
- el tiempo cuenta como pérdida en dinero;
- los resultados pasan al dashboard;
- límites del campo: el máximo legal en México y, por defecto, el promedio.

Las que se toman con datos dentro del plan son el modo de la recomendación (F2) y los valores de la ficha de precios (F3).

## 9. Verificación y seguimiento

**Verificación final:**
- [ ] El «listo cuando» 1–4 desde Unity, con captura.
- [ ] `pytest` completo, con las regresiones sin regenerar.
- [ ] `verificar_terreno` en un campo de 100 ha (4 estrategias × 10 seeds) sin violaciones.
- [ ] Cada precio con origen; las fuentes no verificadas, marcadas.
- [ ] `docs/resultados_finanzas.md` con la flota por tamaño de campo y su sensibilidad.

| Paso | Estado | PR |
|---|---|---|
| F1–F9 | Propuesta | — |

## 10. Revisión del plan

**Vuelta 1, incoherencias:**
- **El reparto.** El borrador lo dejaba para RF «si hace falta», pero el campo generado es un solo lote y con 3 cosechadoras ya fallaría (50/25/25). Pasó a F1.
- **El orden.** El borrador ponía la ficha de precios antes del campo generado. Sin el campo y la medición de F2 no se sabe qué tamaños usar en la sensibilidad, así que va F1 → F2 → F3.
- **Las bandas.** Repartir en bandas iguales «siempre» cambiaba G y la regresión de G. Ahora solo actúa con `real`.

**Vuelta 2, huecos:**
- **Diésel cobrado dos veces** si la renta lo incluye: parámetro `renta_incluye_diesel`.
- **El día 0** no debe perder grano.
- **Campos angostos:** ancho mínimo.
- **Recomendaciones simultáneas:** fila en el servidor.
- **El empate dentro del IC:** regla explícita (la más barata).

**Vuelta 3, a mano** (100 ha, 2+2, con los números de G real):
- **Ritmo:** cada cosechadora va a ~4.5 ha/h, así que 100 ha llevan ≈ 11 h → 2 días de 10 h. Con 1+1 ≈ 22 h → 3 días. La diferencia de días hace que la renta y la pérdida importen, que es lo que se busca.
- **Pérdidas:** con p = 0.5 %/día, el día 1 pierde 0.5 % de lo cosechado ese día y el día 2, 1 %. Son pocas toneladas, pero pesan si la renta diaria es baja.
- **Cómputo:** 7 000 celdas contra 1 772 de G real → del orden de 4× → ~3–4 min por corrida si escala lineal. Por eso F2 existe y va primero.

**Supuestos verificados en el código:**
- `POST /api/simulaciones` acepta `config` completa (`servidor.py:146`, modelo `Simulacion`).
- `_calcular_zonas` parte a la mitad el lote más grande (`mundo.py:280`).
- `cargar_mapa` solo acepta una ruta de archivo (`config.py:132`).
- `viz/dashboard.py` genera HTML estático con las imágenes incrustadas.
- G real: ~50 s por corrida, 4.5 ha/h por cosechadora, y 1+1 tarda 5.4 h en 25.5 ha.
