# Resultados: G realista (máquinas reales, tiempo real y unidades físicas)

El escenario `escenario_g_real` es el campo real de El Pueblito (25.5 ha), con atributos reales de las máquinas:
- **cosechadora** John Deere S7 700, con cabezal de 16 hileras;
- **carro** Kinze 1121 jalado por un tractor John Deere 8R 410.

Cada dato lleva su fuente o su supuesto (`config/maquinas/`, `config/fuentes.json`). El plan está en [`docs/planes/plan_g_realista.md`](planes/plan_g_realista.md) y las decisiones en [`docs/decisiones.md`](decisiones.md) (30 nov 2026).

## Qué cambia respecto a G

| | G con hileras (unidades del simulador) | G realista |
|---|---|---|
| Tick | ~7.2 s implícito, igual para todos | 1.44 s explícito (`mundo.segundos_por_tick`, trace 2.5) |
| Velocidades | todas: 1 celda por tick (~6 km/h) | cosechadora 6 km/h cosechando, 10 en traslado y 5 en la vuelta; carro 15 km/h vacío y 10 cargado |
| Grano | unidades (1 ≈ 65 kg), uniforme | kg, con mapa de rendimiento por seed (4.5 t/ha, CV 10 %) |
| Tolva / carro | 120 / 360 unidades | 7 641 kg / 27 941 kg (fichas) |
| Combustible | ficticio (tanques de 100 000) | L/h por estado: carro según el DLG; cosechadora con supuesto de 240 g/kWh |
| Resultados | ticks | horas, toneladas, litros, ha/h |

Con `anticipada_plus`, G con hileras dura 1966 ticks (≈ 3.9 h a 7.2 s por tick) con 52 min de ocio. G realista dura **2.84 h con 6 min de ocio**. La diferencia es sobre todo el carro: en G avanzaba a 6 km/h; aquí va a 15 km/h vacío.

## Estrategias (4 × 20 seeds, IC 95 %)

`config/experimentos/g_real_estrategias.json`, con la transferencia detenida:

| Estrategia | Duración | Ocio total (2 cosechadoras) | Diésel | L/ha* | ha/h por cosechadora* |
|---|---|---|---|---|---|
| base | 3.10 ± 0.01 h | 33.4 ± 0.6 min | 368 L | 14.4 | 4.1 |
| subasta | 3.11 ± 0.01 h | 34.0 ± 0.6 min | 368 L | 14.4 | 4.1 |
| anticipada | 2.84 ± 0.01 h | 6.0 ± 0.9 min | 383 L | 15.0 | 4.5 |
| **anticipada_plus** | **2.84 ± 0.01 h** | **5.9 ± 0.8 min** | 383 L | 15.0 | 4.5 |

\* Calculados con el combustible y la duración medios: 25.52 ha y 2 cosechadoras.

![Estrategias en G realista](figuras/g_real/estrategias.png)

- **El despacho anticipado sigue siendo lo que más importa:** contra la base, −82 % de ocio y −8.4 % de tiempo (diferencias pareadas, significativas). Gasta 4 % más diésel, porque el carro sale antes y espera encendido.
- **`anticipada` y `anticipada_plus` dan lo mismo en G realista.** Con un carro de 27.9 t (3.7 tolvas), atender desde la bodega y encadenar servicios no cambia nada aquí. No se midió por qué.
- **La subasta empata con la base** (+2 % de ocio), como en G.

## Descarga en marcha (`politica.descarga_en_marcha`)

`anticipada_plus`, 20 seeds, diferencia pareada en marcha − detenida:

| Métrica | Detenida | En marcha | Diferencia |
|---|---|---|---|
| Duración | 2.84 h | 2.77 h | −0.068 ± 0.012 h (−2.4 %) |
| Ocio total | 5.9 min | 10.9 min | +5.0 ± 1.0 min (+85 %) |
| Diésel | 383 L | 448 L | +65 ± 3 L (+17 %) |

- **Con máquinas reales, la descarga en marcha ya no conviene sin más.** La cosecha termina 4 min antes, pero sube el ocio y el diésel: el carro avanza cargado junto a la cosechadora, a 76 L/h (transporte pesado, DLG). En G con hileras bajaba el ocio 19–21 %.
- **No se midió por qué sube el ocio.** Hipótesis: la cita del carro se calcula contando celdas y la cosechadora tarda 5 ticks por celda, así que el carro llega a destiempo y cae a la transferencia detenida. Es una mejora posible.
- **Atasco corregido.** En las seeds 7–9 la cita quedaba en el paso del traslado de la cosechadora, y los dos se esperaban hasta las 8 h. Ahora la cita no puede estar en ese paso (`tests/test_tiempo_real.py`).

## Sensibilidad a los supuestos (`anticipada_plus`, 10 seeds)

| Supuesto | Valores | Duración | Ocio total | Diésel |
|---|---|---|---|---|
| Rendimiento (supuesto de 4.5 t/ha; el SIAP da 3–6 en la región) | 3 / 4.5 / 6 t/ha | 2.79 / 2.84 / 2.90 h | 3.1 / 5.9 / 6.2 min | 352 / 383 / 405 L |
| Carro vacío (supuesto de 15 km/h) | 10 contra 15 km/h | 2.93 contra 2.84 h | **14.7 contra 5.9 min** | 391 contra 383 L |
| Carro cargado (supuesto de 10 km/h) | 7.5 contra 10 km/h | 2.86 contra 2.84 h | 6.0 contra 5.9 min | 404 contra 383 L |

![Sensibilidad al rendimiento](figuras/g_real/sens_rendimiento.png)

- **El supuesto que más pesa es la velocidad del carro vacío.** Bajarla de 15 a 10 km/h multiplica el ocio por 2.5. Es el primer dato que conviene medir en El Pueblito.
- **El rendimiento mueve poco el tiempo** (±2 %): la cosecha la marca el ritmo de la cosechadora por celda, no el grano.
- **Las velocidades del carro solo pueden ser 30/k km/h** (30, 15, 10, 7.5) con ticks de 1.44 s, así que la sensibilidad usa esos niveles y no ±20 %.

## Verificación

- **`tools/verificar_terreno.py --escenario escenario_g_real`:** 80/80 corridas sin fallas, con y sin descarga en marcha. 0 colisiones, 0 bloqueos, 0 violaciones de R12, R13 y R15 (nadie cambia de celda antes de su velocidad máxima) y 100 % entregado.
- **Contrastes de orden de magnitud de las fichas** (`tests/test_fichas.py`): la tolva se llena en 14 min, descarga en 71 s, el carro recibe 3.7 tolvas y la cosechadora trabaja a 7.3 ha/h teóricas.
- **Consumo:** 14–15 L/ha, dentro del orden de magnitud de la cosecha de maíz.

## Limitaciones

- **Fuentes sin reverificar.** Solo el DLG del 8R 410 se reverificó (PDF). Las fichas de Deere y Kinze y el bushel del USDA no se pudieron reabrir (páginas con JavaScript o 403) y van con `verificada: false`.
- **Supuestos sin medir:** el rendimiento (el dato municipal del SIAP no se pudo descargar), el consumo específico de la cosechadora (240 g/kWh) y las velocidades.
- **Velocidad de traslado de la cosechadora:** con la rejilla de 1.44 s, 12 km/h queda en 10 km/h (−17 %).
- **Flota y zonas:** con 3 cosechadoras la cosecha tarda lo mismo que con 2, porque las zonas se reparten por lote completo. Es un requisito de RF (recomendación de flota), en [`docs/plan_terreno.md`](plan_terreno.md).
- **M1 en G realista:** no hay tablas entrenadas para G realista; `qlearning` y `sarsa` no se ofrecen ahí.
