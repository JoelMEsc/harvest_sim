# harvest_sim — Cosecha multiagente: cosechadoras, carros y el campo real

Reto agrícola multiagente con John Deere · Equipo 3 · TC2008B.

**Carpeta de Drive con evidencias:** [Google Drive](https://drive.google.com/drive/folders/1XX1WP433XIvwLuCjnjkFnRm9IYrBwJON?usp=sharing)

Las **cosechadoras** recorren un campo en cuadrícula en serpentina. Cuando una se llena (o está por llenarse), pide un **carro recolector**, que va hasta ella, recibe el grano y lo lleva a la **bodega**. El tiempo que la cosechadora pasa llena esperando al carro es el **tiempo ocioso**, la métrica principal del reto.

- **Línea base reactiva** (primera entrega): el carro sale solo cuando la cosechadora ya está llena.
- **Estrategias de coordinación** (segunda entrega): subasta Contract Net y despacho anticipado.
- **Campo real** (escenario G): El Pueblito (Teocaltiche, Jalisco), con su forma, caminos y relieve sacados del KML y del DEM.
  - En una cuadrícula de 12 m orientada con los surcos.
  - Reglas nuevas: R12, nadie sale del predio; R13, los carros no pisan el cultivo en pie.
  - Con hileras: cabeceras, pasadas paralelas a las hileras, vueltas Dubins (R14) y descarga en marcha.
- **Mejoras** (desactivadas por defecto): despacho aprendido M1, con Q-learning y SARSA escritos por el equipo.
- **G realista y recomendación de flota:** máquinas reales con fuentes, tiempo real, kg y litros. Para un campo rectangular de hasta 200 ha, cuántas cosechadoras y carros rentar según la ganancia neta y el plazo, con precios de México con fuente, un dashboard en pesos y un panel en Unity.

La simulación está escrita en Python y produce un log por corrida (`trace.json`). El visor, las métricas, las gráficas, los experimentos y el dashboard **solo leen ese archivo**: la simulación es la única fuente de verdad.

> **Estado (3 de diciembre de 2026): presentación final.** Todo está en `main`, con la etiqueta `v1.0-final` (también en el repositorio de Unity).
> - Segunda entrega: escenarios A–F, subasta Contract Net, despacho anticipado, combustible, costo J y servidor FastAPI.
> - Campo real de El Pueblito (escenario G, trace 2.3).
> - Hileras reales con vueltas Dubins y descarga en marcha (trace 2.4).
> - Despacho aprendido M1 (Q-learning y SARSA).
> - G con incertidumbre.
> - G realista (máquinas reales, trace 2.5) y recomendación de flota por ganancia neta con plazo (RF, F1–F9).
> - Bot de Telegram, fase 1 (`bot/`): corre escenarios, simula campos y recomienda flotas desde el chat.
> - Dashboard web (`web/`, Vite + React) que lee las corridas publicadas en Firestore: ver [`web/README.md`](web/README.md).
> - Un segundo campo real, el **campo de pivote en medio círculo** (`escenario_medio_circulo`), convertido desde su KML y simulado con la configuración final (máquinas reales, hileras, velocidad por suelo y descarga en marcha).
>
> Hay 1053 pruebas de la simulación y 17 del bot. A, B y C siguen dando exactamente las métricas de la primera entrega, y G tiene su propia regresión.
>
> - **Para usarlo:** [`docs/manual_usuario.md`](docs/manual_usuario.md).
> - **Para retomarlo:** [`docs/estado_y_pendientes.md`](docs/estado_y_pendientes.md).
> - **Visualización 3D:** [`harvest-simu-visualization`](https://github.com/GioMax102/harvest-simu-visualization).

---

## Cómo probarlo (demostración paso a paso)

Seis pasos, de lo más rápido a lo más completo. Cada uno sirve solo; los tiempos son de una máquina de 24 hilos (2 de diciembre de 2026). El detalle de cada herramienta está en el [manual de usuario](docs/manual_usuario.md).

**Requisitos:**
- Python 3.12;
- para el paso 5, Unity **6000.3.7f1**;
- para el paso 6, una cuenta de Telegram.

**1. Instalar** (una vez, desde la carpeta `harvest_sim`):

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate; en cada terminal nueva
pip install -r requirements.txt
pip install -e .
```

**2. Simular el campo real y revisar el resultado** (~40 s):

```bash
python -m harvest_sim.cli config/escenario_g_real.json --estrategia anticipada_plus --seed 0
python tools/validar_trace.py runs/escenario_g_real/trace.json      # OK: el trace cumple el contrato
```

- **Qué imprime:** las métricas. Con seed 0: 25.5 ha cosechadas en **2.58 h** y **114.8 t** entregadas.
- **Gráficas:** `runs/escenario_g_real/`.
- **Un escenario chico en 2D** (menos de 1 s): `python -m harvest_sim.cli config/escenario_a.json` y luego `python viz/viewer.py runs/escenario_a/trace.json`. `Espacio` pausa y las flechas avanzan.

**3. Todos los resultados en una página** (~2 min):

```bash
bash scripts/correr_todos.sh     # simula A–G, valida, grafica, corre los experimentos y arma el dashboard
```

Abre **`runs/dashboard.html`** en el navegador. Tiene tres paneles:
- **entorno:** cuadros de cada escenario;
- **indicadores:** métricas y gráficas;
- **experimental:** comparación de estrategias con 20 seeds, mapas de calor y sensibilidad.

**4. ¿Cuántas máquinas rentar?** (~5 s para un campo de 6 ha):

```bash
python tools/recomendar_flota.py --largo 300 --ancho 200 --plazo-dias 1 --salida runs/flota.json
python viz/dashboard_finanzas.py --recomendacion runs/flota.json --salida runs/flota.html
```

La terminal imprime la flota recomendada, la ganancia de cada flota en pesos con su IC 95 % y si la recomendación cambia cuando un precio sube o baja 20 %. `runs/flota.html` muestra lo mismo con gráficas y el origen de cada precio. Campos más grandes tardan más: 100 ha, unos 25 min.

**5. Verlo en 3D con Unity** (dos programas a la vez):

1. Terminal 1: `bash scripts/servidor.sh`. Responde en http://127.0.0.1:8000/api/salud y tiene documentación en `/docs`.
2. Abre [`harvest-simu-visualization`](https://github.com/GioMax102/harvest-simu-visualization) con Unity 6000.3.7f1. Usa la rama `main`, con cámaras, modo noche, minimapa y filtros de visualización.
3. Abre la escena `Assets/Scenes/HarvestPlayback.unity` y pulsa **Play**.
4. Pulsa **Simular**: «El Pueblito · máquinas reales» ya viene elegido.
   - También está «Campo de pivote (medio círculo) · máquinas reales», en el grupo «Campo real».
   - Teclas: `H` muestra todos los controles, `1`–`7` cambian de cámara, `N` activa el modo noche, `M` el minimapa y `V` los filtros de accesibilidad.
   - **Campo nuevo** simula un campo propio o pide la recomendación de flota, con su dashboard.
   - **Plazo para cosechar** (en los dos mapas reales, en la pestaña «Escenario» del panel lateral): escribe cuánto tiempo hay antes de que el grano se eche a perder («2 semanas», «14 días»; 8 h de trabajo al día) y pulsa **Simular**. El servidor elige la flota de mayor ganancia que termina a tiempo, la verifica simulando y Unity reproduce esa flota. Vacío: la flota del escenario (2+2).

**6. Desde Telegram** (opcional):

1. Crea el bot con `@BotFather` y configura `bot/.env` siguiendo [`docs/tutorial_bot_telegram.md`](docs/tutorial_bot_telegram.md).
2. Con el servidor del paso 5 encendido, en otra terminal: `cd bot && python -m harvest_bot`. Usa su propio entorno, con `bot/requirements.txt`.
3. En el chat:
   - `/escenarios` lista los escenarios con botones;
   - `/campo 300 200 1 1` da los costos en pesos y adjunta el dashboard;
   - `/recomendar 300 200 1` va mostrando el avance.

**Comprobar que todo funciona:**
- `pytest` corre las 1053 pruebas (~5 min en Linux). En Windows fallan 5 que dependen de Linux (rutas `/tmp`, el fin de línea del KML y la codificación al leer el dashboard); en el CI pasan todas.
- `PYTHONPATH=bot:src pytest bot/tests` corre las 17 del bot. Necesitan `bot/requirements.txt`.
- `bash scripts/verificar_instalacion.sh` instala desde cero en una carpeta temporal y corre todo.

La simulación es **reproducible**: el mismo escenario con la misma `seed` produce siempre el mismo `trace.json`, byte a byte.

Otras formas de correr las estrategias y el campo real:

```bash
python -m harvest_sim.cli config/escenario_e.json --estrategia anticipada_plus --seed 3
python -m harvest_sim.cli config/escenario_g.json --estrategia anticipada_plus               # campo real (trace 2.3), ~11 s
python tools/correr_experimento.py config/experimentos/estrategias.json --procesos 8   # D, E, F × 4 estrategias × 20 seeds
python tools/correr_experimento.py config/experimentos/terreno_g_estrategias.json --procesos 8   # G (campo real) × 4 estrategias × 20 seeds
python tools/verificar_terreno.py                                                       # reglas R10, R12 y R13 en G desde el trace
python -m harvest_sim.cli config/escenario_g_hileras.json --estrategia anticipada_plus     # G con hileras: cabecera, pasadas, vueltas Dubins (trace 2.4)
python tools/verificar_terreno.py --movimiento hileras                                   # lo mismo con hileras (y R14)
python -m harvest_sim.cli config/escenario_g_en_marcha.json --estrategia anticipada_plus  # H6: el carro recibe al lado, sin que la cosechadora se detenga
python -m harvest_sim.cli config/escenario_g_incertidumbre.json --estrategia anticipada_plus --seed 5   # G con rendimiento variable y mensajes retrasados
python tools/kml_a_mapa.py --figura docs/figuras/terreno/el_pueblito_mapa.png          # regenera config/mapas/el_pueblito.json desde el KML
python -m harvest_sim.cli config/escenario_medio_circulo.json --estrategia anticipada_plus   # campo de pivote en medio círculo, configuración final (~8 s)
python tools/kml_a_mapa.py config/mapas/campo_medio_circulo.convertidor.json             # regenera su mapa desde el KML
```

---

## Resultados

**Campo de pivote en medio círculo** (`escenario_medio_circulo`, `anticipada_plus`, seed 0): 14.5 ha en dos lotes partidos por un camino central, con la estación de trabajo del KML como patio de la bodega y las bases. Con la configuración final (máquinas reales, hileras, velocidad por suelo y descarga en marcha) la cosecha tarda **1 h 15 min** (3134 ticks), entrega **62.6 t** (100 %), con 3.2 % de ocio, 0 colisiones, 0 pasos sobre cultivo y 9 descargas en marcha que llevan 53 de las 62.6 t.

**Recomendación de flota** (detalle en [`docs/resultados_finanzas.md`](docs/resultados_finanzas.md)):
- **Sin plazo gana la flota mínima (1+1)** en 25, 50, 100 y 200 ha (en 200 ha tarda 5 días). Con cobro por hora, una flota más grande paga casi las mismas horas-máquina, más el tiempo ocioso, y solo ahorra unas toneladas de pérdida.
- **Lo que decide es el plazo:** 100 ha en 1 día → 3+3; 200 ha en 2 días → 3+2 (o 4+3, empatadas). Con jornadas de 8 o 12 h la recomendación cambia.
- **La ganancia de la cosecha ronda 17 700–20 200 MXN/ha** con cualquier flota recomendada. A los precios de noviembre de 2026 y con 4.5 t/ha, el ciclo completo deja pérdida: el punto de equilibrio está en ~11.4 t/ha, como en FIRA.

**Terreno real, escenario G** (detalle en [`docs/resultados_terreno.md`](docs/resultados_terreno.md)): en El Pueblito el despacho anticipado baja el ocio de las cosechadoras un 52 % (55 % con `anticipada_plus`) y el costo J un 28 %, porque los traslados desde la bodega son largos. Respetar el cultivo en pie (R13) cuesta entre 1.4 % y 2.2 % más de tiempo, y evita que los carros con despacho anticipado pasen hasta 864 m sobre maíz sin cosechar. El relieve (pendiente media de 1.5 %) sube el combustible un 1.6 % con el factor por defecto. 340 corridas; con R13, 0 colisiones, 0 salidas del predio y 0 m de carro sobre cultivo.

**Hileras y descarga en marcha** (detalle en [`docs/resultados_hileras.md`](docs/resultados_hileras.md)):
- Con hileras reales la cosecha tarda 29–35 % más, pero sin cortar hileras, sin pisar cultivo y sin vueltas de radio 0.
- La descarga en marcha (el carro recibe al lado mientras la cosechadora avanza) baja el ocio un 19–21 %.

**G realista** (detalle en [`docs/resultados_g_real.md`](docs/resultados_g_real.md)): con máquinas reales (S7 700 y Kinze 1121 con 8R 410), cada dato con su fuente o su supuesto, la cosecha de El Pueblito tarda 2.84 h con `anticipada_plus` (3.10 h con la base), con 6 min de ocio, unos 15 L/ha de diésel y 4.5 ha/h por cosechadora. El supuesto que más pesa es la velocidad del carro vacío: a 10 km/h en lugar de 15, el ocio se multiplica por 2.5.

**Despacho aprendido M1** (detalle en [`docs/resultados_mejoras.md`](docs/resultados_mejoras.md)):
- SARSA baja el ocio un 37 % contra el umbral fijo en G por celdas.
- Reentrenado con descarga en marcha y evaluado con incertidumbre que no vio al entrenar, baja el ocio un 26 % (±7.6 %) y el tiempo un 6 %.

**G con incertidumbre** (detalle en [`docs/resultados_terreno.md`](docs/resultados_terreno.md)): con rendimiento variable y mensajes retrasados, `anticipada_plus` baja el ocio un 41 % (±2.5 %) contra la base. Son 20 seeds con IC 95 % reales.

**Segunda entrega** (detalle, IC 95 % y figuras en [`docs/resultados_entrega2.md`](docs/resultados_entrega2.md)): en D y E, atender desde la bodega y encadenar servicios (`anticipada_plus`) baja el ocio de las cosechadoras entre 36 % y 40 % y el costo J entre 31 % y 36 %; el umbral de aviso por sí solo apenas cambia el ocio (−1 %); la capacidad del carro solo importa cuando la política la usa; y en F (combustible escaso e incertidumbre) la línea base le gana a la subasta. 640 corridas sin colisiones ni bloqueos.

**Línea base (primera entrega).** Con los escenarios A, B y C (generados con `bash scripts/correr_todos.sh`; la tabla completa queda en `runs/comparacion/resumen.md`):

| Escenario | Campo | Capacidad cosechadora / carro | Tasas (transferencia / descarga) | Completación (ticks) | Tiempo ocioso (ticks) | % ocioso | Ciclos | Colisiones | Grano entregado |
|---|---|---|---|---|---|---|---|---|---|
| A | 8 × 6 | 10 / 20 | 2 / 4 | 134 | 50 | 37,0 % | 5 | 0 | 100 % |
| B | 10 × 8 | 15 / 30 | 3 / 5 | 193 | 72 | 37,1 % | 6 | 0 | 100 % |
| C | 8 × 6 | 5 / 10 | 1 / 1 | 262 | 153 | 58,2 % | 10 | 0 | 100 % |

En el escenario C (capacidades chicas y tasas lentas) la cosechadora se vuelve a llenar antes de que el carro regrese, y el tiempo ocioso sube al 58 %. El experimento `config/experimentos/tasa_transferencia.json` muestra que subir la tasa de transferencia de 1 a 5 acorta la corrida de 158 a 120 ticks en A, de 246 a 182 en B y de 262 a 224 en C, con rendimientos decrecientes.

---

## Cómo funciona

```
config/escenario_X.json
        │
        ▼
python -m harvest_sim.cli ──► simulacion.ejecutar
                                 ├─ Mundo (grid o mapa real, bodega, bases, zonas, grano, combustible)
                                 ├─ Cosechadora y Carro (máquinas de estados)
                                 ├─ rutas.py (BFS y rutas en el tiempo con reservas)
                                 └─ Buzon (LLENA, subasta Contract Net, TRANSFERENCIA_TERMINADA)
                                 │
                                 ▼  TraceBuilder (harvest_sim/datos)
                       runs/escenario_X/trace.json   ◄── único contrato entre módulos
                                 │
       ┌─────────────┬───────────┼──────────────┬──────────────────┐
       ▼             ▼           ▼              ▼                  ▼
  validar_trace   métricas    gráficas     experimentos       visor 2D y dashboard
```

- **Cada tick:** se entregan los mensajes del tick anterior, actúa la cosechadora, actúa el carro y se registra lo que cambió. Un mensaje enviado en `t` se lee en `t+1`.
- **El log** guarda solo cambios: posición, estado, carga y combustible de cada agente, celdas cosechadas, depósitos, bloqueos, restricciones y mensajes, cada uno con su acto comunicativo (`LLENA` es una petición, `PROPUESTA` una oferta, `TRANSFERENCIA_TERMINADA` un aviso). Cada tick lleva un checksum.
  - A–F escriben el formato **2.2**.
  - G, que trae mapa, escribe el **2.3**: caminos, fuera de campo, lotes, relieve y formas reales.
  - Con `politica.movimiento = "hileras"` escribe el **2.4**: cabecera, pasadas y la curva de cada vuelta (`TRAYECTORIA`).
  - Con la sección `real` (G realista) escribe el **2.5**: `segundos_por_tick` y grano en kg.
  - El validador acepta de 2.1 a 2.5. Cada versión solo agrega campos a la anterior.
- **Reglas R1–R14.** Dentro del mapa, un paso por tick, nunca dos agentes en la misma celda, transferencia solo entre vecinos, conservación del grano, obstáculos (R10), combustible nunca negativo (R11), nadie fuera del predio (R12), carros fuera del cultivo en pie (R13) y, con hileras, entrar a una pasada solo de frente (R14). Las pruebas de mundo y de integración las verifican en cada tick de las corridas reales.

El detalle está en las especificaciones ([primera entrega](docs/especificacion_primera_entrega.md), [segunda entrega](docs/especificacion_segunda_entrega.md) y [terreno](docs/especificacion_terreno.md)) y en [`docs/ontologia.md`](docs/ontologia.md).

---

## Uso paso a paso

### Simular un escenario

```bash
python -m harvest_sim.cli config/escenario_a.json                 # runs/escenario_a/trace.json y sus gráficas
python -m harvest_sim.cli config/escenario_a.json --sin-plots     # solo el trace
python -m harvest_sim.cli config/escenario_a.json --silencioso    # sin el log de consola (--detallado: todo)
python -m harvest_sim.cli config/escenario_a.json --salida otra/carpeta
python -m harvest_sim.cli config/escenario_g.json --estrategia anticipada --seed 0   # campo real; también --estrategia base, subasta, anticipada_plus
```

En la consola se imprime lo que pasa (cambios de estado, mensajes y depósitos), por ejemplo `t=013 | MSG #1 LLENA cosechadora_1 -> carro_1 {x: 6, y: 2, carga: 10} (se entrega en t=014)`. Si algo falla, la CLI termina con código 1 y el error en `stderr`.

### Ver una corrida en 2D

```bash
python viz/viewer.py runs/escenario_a/trace.json
python viz/viewer.py runs/escenario_a/trace.json --guardar-cuadros runs/escenario_a/cuadros --cada 10   # PNG sin ventana
python viz/viewer.py runs/escenario_g/trace.json      # campo real: caminos, fuera del predio y obstáculos del mapa
```

El campo real en 3D (relieve, caminos y contornos de los lotes) se ve en Unity: [`harvest-simu-visualization`](https://github.com/GioMax102/harvest-simu-visualization). Para pasarle traces, usa `python tools/exportar_traces_unity.py <Assets/Data/Traces>`, que corre todos los escenarios de `config/` (incluido G), los valida y los copia.

Controles: `Espacio` pausa y reanuda, flechas avanzan o retroceden un tick, `Inicio` / `Fin` van a los extremos, `+` / `-` cambian la velocidad, `Esc` sale.

### Dashboard

```bash
python viz/dashboard.py runs/escenario_{a,b,c,d,e,f,g} --salida runs/dashboard.html
```

Tres paneles: **entorno** (cuadros del visor), **indicadores** (métricas y gráficas de cada escenario) y **experimental** (parámetros de cada escenario, comparación, tabla, mapas de calor y sensibilidad). Las imágenes van incrustadas, así que el HTML se puede compartir solo. Lee resultados ya generados: corre antes la simulación, `viz/plots.py`, el experimento y el visor con `--guardar-cuadros` (o simplemente `scripts/correr_todos.sh`).

### Validar un log

```bash
python tools/validar_trace.py runs/escenario_*/trace.json
```

Imprime `OK` o cada error con el tick, el evento y el campo (por ejemplo, `tick 14, evento 2 (DEPOSITO): entregado_total 7, se esperaba 6`), y termina con código 1 si hay errores.

### Gráficas y tabla resumen

```bash
python viz/plots.py runs/escenario_a/trace.json runs/escenario_b/trace.json runs/escenario_c/trace.json
python viz/plots.py runs/escenario_a/trace.json --agente cosechadora_1     # una cosechadora en vez del promedio
python viz/plots.py runs/escenario_g/trace.json --sin-comparacion          # solo las gráficas del trace, sin tocar runs/comparacion
```

La comparación entre escenarios acepta hasta 6 (A–F). G dura unas 10 veces más, así que `correr_todos.sh` le hace solo sus gráficas propias.

| Archivo | Pregunta que responde |
|---|---|
| `runs/<escenario>/plots/1_linea_de_tiempo_estados.png` | ¿Qué hace cada agente en cada tick? |
| `2_ocioso_acumulado.png` | ¿Cuánto ha esperado la cosechadora hasta ahora? |
| `3_distancia_cosechadora_carro.png` | ¿Qué tan lejos está el carro? |
| `4_flujo_del_grano.png` | ¿Cuánto grano llegó a la bodega y cuánto va en camino? |
| `7_combustible.png` | ¿Cuánto combustible le queda a cada agente? (traces con combustible: 2.2 en adelante) |
| `5_mapa_espera.png`, `6_mapa_trafico.png` | ¿Dónde espera la cosechadora? ¿Por dónde pasan los agentes? |
| `runs/comparacion/comparacion_escenarios.png` | ¿Cómo se comparan los escenarios (6 indicadores)? |
| `runs/comparacion/resumen.csv`, `resumen.md` | Todas las métricas (CSV) y las principales (Markdown) |

### Experimentos (barrido de parámetros)

```bash
python tools/correr_experimento.py config/experimentos/tasa_transferencia.json
python tools/correr_experimento.py config/experimentos/estrategias.json --procesos 8
```

| Experimento | Qué compara |
|---|---|
| `tasa_transferencia.json` | A, B y C con tasas de transferencia de 1 a 5 (primera entrega) |
| `estrategias.json` | D, E y F × 4 estrategias × 20 seeds (principal de la segunda entrega) |
| `estrategias_incertidumbre.json` | D con incertidumbre × 4 estrategias × 20 seeds |
| `umbral_aviso.json`, `capacidad_carro.json` | Umbral de aviso y capacidad del carro en D |
| `terreno_g_estrategias.json` | G (campo real) × 4 estrategias × 20 seeds |
| `terreno_g_pendiente.json` | G con el factor de pendiente de 0 a 8 |
| `terreno_g_r13.json` | G con R13 contra G sin R13 (compactación del suelo) |
| `m1_despacho.json`, `m1_despacho_incertidumbre.json` | Despacho aprendido (Q-learning y SARSA) contra el umbral fijo y la subasta, en D y G (M1) |
| `terreno_g_incertidumbre.json` | G con incertidumbre × 4 estrategias × 20 seeds (IC reales en el campo real) |
| `hileras_g.json`, `hileras_g_en_marcha.json` | G por hileras × 4 estrategias, y transferencia detenida contra descarga en marcha |
| `m1_despacho_hileras.json` | M1 con hileras (tablas de `escenario_g_hileras`) |
| `m1_despacho_en_marcha.json`, `m1_despacho_en_marcha_incertidumbre.json` | M1 con descarga en marcha (tablas de `escenario_g_en_marcha`), sin y con incertidumbre |

Un experimento es un JSON en `config/experimentos/` con estos campos:
- los escenarios;
- las estrategias (opcional);
- el barrido, `{"parámetro": [valores]}`; una clave con punto entra a una sección, como `"politica.respetar_cultivo"`;
- las seeds o las repeticiones;
- la métrica a graficar.

Escribe en `runs/experimentos/<nombre>/`:
- `resultados.csv`: una fila por corrida;
- `resumen.csv`: media, desviación estándar e intervalo de confianza del 95 %;
- con estrategias, `comparacion.csv` (pareada contra `base`) y `ablacion.csv` (costo J);
- las gráficas de sensibilidad y de estrategias.

Con `"referencia": "<estrategia>"`, la comparación pareada se hace contra esa estrategia en vez de `base`. Sin incertidumbre (A–E y las variantes de G sin ella), todas las seeds dan lo mismo y el resumen lo indica («sin variación»). `escenario_g_incertidumbre` y los barridos de `incertidumbre.*` sí varían.

### Mejoras: despacho aprendido (M1)

```bash
python tools/entrenar_despacho.py config/escenario_g.json --algoritmo qlearning --episodios 60   # config/aprendizaje/qtabla_qlearning_escenario_g.json
python -m harvest_sim.cli config/escenario_g.json --estrategia qlearning                         # corre con la tabla, sin explorar
```

En Unity se ven las decisiones (placa «Q: pide carro» y tarjeta con el estado y los valores Q); los traces de ejemplo están en `harvest-simu-visualization/Assets/Data/Traces/mejoras/`. En vez de pedir carro al pasar un umbral fijo, la cosechadora consulta una tabla Q aprendida (Q-learning o SARSA escritos por el equipo, con estados, acciones, recompensas y cliff). Está desactivada por defecto. Formulación: [`docs/especificacion_mejoras.md`](docs/especificacion_mejoras.md). Resultados: [`docs/resultados_mejoras.md`](docs/resultados_mejoras.md).

### Costos y recomendación de flota

```bash
python tools/recomendar_flota.py --largo 1000 --ancho 1000 --plazo-dias 1 --salida runs/flota_100ha.json   # ~25 min con 11 procesos
python viz/dashboard_finanzas.py --recomendacion runs/flota_100ha.json --salida runs/flota_100ha.html
```

- **Qué hace:** recomienda cuántas cosechadoras y carros rentar para un campo rectangular de hasta 200 ha. Estima todas las flotas, simula las más prometedoras con 3 seeds y elige la de mayor ganancia de la cosecha que termina en el plazo (sin `--plazo-dias`, no hay plazo).
- **Qué entrega:** la recomendación con su IC 95 % y la sensibilidad a cada precio ±20 %.
- **Precios:** `config/precios/mexico_2026.json`, cada uno con su fuente o su supuesto.
- **Con el servidor:** `POST /api/recomendaciones` y `/dashboard/{id}`; en Unity, el panel «Campo nuevo».
- **En los mapas reales, con plazo:** `POST /api/flota_por_plazo {"escenario", "plazo_dias"}` (o `"limite_h"` en horas de trabajo) elige la flota de mayor ganancia que cosecha El Pueblito o el medio círculo antes del plazo. Cada día de plazo son 8 h de trabajo, la jornada del escenario, y la ganancia resta la renta y el grano perdido por día de retraso. Estima las flotas de hasta 4 cosechadoras y 3 carros con la geometría del mapa y una calibración medida (error medio de 2–3 %). Luego simula la elegida y, si la estimación se equivocó, prueba otra (hasta 3 corridas). El trace de esa flota queda en la caché del servidor. Detalle en [`docs/decisiones.md`](docs/decisiones.md) (2026-12-03).
- **Contrato:** [`docs/especificacion_terreno.md`](docs/especificacion_terreno.md) §16.

### Datos de ejemplo (sin la simulación)

```bash
python tools/generar_trace_ejemplo.py --escenarios     # 3 traces en runs/ejemplo/
bash scripts/correr_todos.sh --ejemplo                 # todo el flujo con esos datos
```

Sirven para probar el visor, las gráficas y las herramientas sin depender de la simulación. **No** son resultados. `python tools/generar_trace_ejemplo.py` regenera `tests/fixtures/trace_ejemplo.json`, el log de las pruebas.

### Desde Python

```python
from harvest_sim.config import cargar_config
from harvest_sim.simulacion import ejecutar
from harvest_sim.datos import escribir_trace, cargar_trace, validar_trace, calcular_metricas, reconstruir

trace = ejecutar(cargar_config("config/escenario_a.json"))
escribir_trace(trace, "runs/escenario_a/trace.json")
validar_trace(trace)                          # [] si cumple el formato
m = calcular_metricas(trace)                  # también vienen en trace["metricas"]
m["tiempo_ocioso_cosechadora"], m["por_agente"]["carro_1"]
for estado in reconstruir(trace):             # estado completo de cada tick
    ...
```

---

## Parámetros

Cada escenario es un JSON en `config/` (nada de valores fijos en el código):

```json
{
  "nombre": "escenario_a", "seed": 0, "ancho": 8, "alto": 7,
  "num_carros": 1, "num_cosechadoras": 1, "grano_por_celda": 1,
  "capacidad_cosechadora": 10, "capacidad_carro": 20,
  "tasa_transferencia": 2, "tasa_descarga": 4, "max_ticks": 5000,
  "obstaculos": {"celdas": [], "regiones": []}
}
```

- **Sin mapa (A–F):**
  - la fila `y = 0` es de servicio: bodega en `(0, 0)` y las bases de los agentes;
  - el campo son las filas `y ≥ 1`, menos los obstáculos (`celdas` y `regiones`).
- **Con mapa (G):**
  - `"mapa": "mapas/el_pueblito.json"` trae el tamaño, los obstáculos, los caminos, la bodega, las bases y el relieve;
  - el escenario solo fija los agentes, las capacidades, las tasas y la política (ver `config/escenario_g.json`).
- **Agentes:** cualquier número de cosechadoras y carros (`num_cosechadoras`, `num_carros`); cada cosechadora cosecha su franja o zona.
- **Tasas:** son unidades de grano por tick; transferir o descargar `q` unidades dura `ceil(q / tasa)` ticks.
- **Secciones opcionales.** Cada una tiene valores por defecto que reproducen la línea base:
  - `politica`:
    - `asignacion` directa o subasta, `umbral_aviso`, `atender_desde_bodega`, `encadenar_servicios` y `respetar_cultivo`;
    - `movimiento` (`celdas` o `hileras`) y `descarga_en_marcha` (requiere hileras);
    - `aviso` y `qtabla` (M1, despacho aprendido);
  - `maquinas`: radios de giro y velocidades (solo cuentan con hileras);
  - `incertidumbre`: rendimiento por celda, duración extra y retraso de mensajes;
  - `combustible`: tanques, consumos, reserva, recarga y `factor_pendiente`;
  - `costo`: los pesos de J.
- **Estrategias:** `--estrategia` en la CLI aplica una de las 4 de coordinación (`base`, `subasta`, `anticipada`, `anticipada_plus`) sobre la política. También acepta las aprendidas (`qlearning`, `sarsa`), que necesitan una tabla entrenada en `config/aprendizaje/` (ver «Mejoras»).
- **Validación:** `cargar_config` valida todo y falla con un mensaje claro (capacidades, ancho mínimo, enteros positivos, mapa coherente con el escenario…).

---

## Pruebas y CI

```bash
pytest                                                    # 1053 pruebas
pytest tests/test_integracion.py                          # corridas completas de A–F (y D, E, F con las 4 estrategias)
pytest tests/test_terreno_integracion.py                  # G completo: R10, R12, R13 y compactación del suelo
python tools/verificar_terreno.py                         # G × 4 estrategias × 20 seeds (~3 min), revisado desde el trace
pytest tests/test_regresion.py                            # A, B y C contra las métricas de v0.1
pytest tests/test_regresion_g.py                          # G (celdas, hileras, en marcha) y G real contra su línea base; ~1 min
pytest tests/test_finanzas.py tests/test_flota.py         # costos en pesos y recomendación de flota (cuentas a mano, ranking, plazo)
pytest tests/test_mundo.py::test_serpentina_cubre_todo_el_campo
```

| Archivo | Qué prueba |
|---|---|
| `test_config.py`, `test_mundo.py`, `test_rutas.py` | Configuración, layout, serpentina, reglas físicas y rutas |
| `test_mensajes.py`, `test_cosechadora.py`, `test_carro.py` | Buzón y máquinas de estados de los agentes |
| `test_integracion.py` | R1–R11, terminación, mensajes y retraso, subasta, pasillo E (4 estrategias × 20 seeds), recargas, checksums y reproducibilidad sobre las corridas reales |
| `test_regresion.py` | A, B y C dan las métricas guardadas de `v0.1-entrega1` |
| `test_regresion_g.py` | G congelado: métricas y huella de todos los ticks. Se regenera a propósito con `tools/generar_regresion_g.py` |
| `test_cosechadora_subasta.py`, `test_servidor.py` | Cosechadora administradora de la subasta y servidor FastAPI |
| `test_trace.py`, `test_metricas.py`, `test_campo.py`, `test_validador.py`, `test_generador.py`, `test_experimentos.py`, `test_plots.py` | Log, métricas, campo, validador, experimentos y gráficas |
| `test_viewer.py`, `test_dashboard.py` | Visor (2.1 a 2.4) y dashboard sin ventana |
| `test_formato_23.py`, `test_mapa.py`, `test_relieve.py` | Trace 2.3, conversión del KML al mapa (área, caminos soldados, red conectada) y relieve del DEM |
| `test_mundo_mapa.py`, `test_terreno_integracion.py` | Mundo con mapa (R12, R13, zonas, bodega y bases del mapa), corrida completa de G y G con incertidumbre (cosechadora llena sin acceso para carros) |
| `test_hileras.py` | Hileras: cabeceras, pasadas, orden snake, Dubins, A* con rumbo, R14 y descarga en marcha |
| `test_exportar_unity.py` | Exportación de traces para Unity |
| `test_aprendizaje.py` | Despacho aprendido (M1): estado, Q-learning contra SARSA, cliff, respaldo del umbral, tablas y reproducibilidad |

GitHub Actions (`.github/workflows/ci.yml`) corre `pytest` con Python 3.12 en cada push y pull request a `main`, `development` y las ramas personales.

---

## Estructura del repositorio

```
config/                  escenarios A–G (G también con hileras, en marcha, incertidumbre y G realista) y el campo de pivote (escenario_medio_circulo);
                         experimentos en config/experimentos/; mapas reales en config/mapas/ (KML, JSON y DEM de El Pueblito y del medio círculo);
                         tablas Q entrenadas en config/aprendizaje/; fichas de máquinas en config/maquinas/, precios en config/precios/ y fuentes en config/fuentes.json
src/harvest_sim/
├── config.py            carga y validación de la configuración
├── mundo.py             grid, bodega, bases, serpentina, grano y eventos del mundo
├── rutas.py             BFS, celda objetivo y resolución de conflictos
├── mensajes.py          tipos de mensaje y buzón
├── cosechadora.py       máquina de estados de la cosechadora
├── carro.py             máquina de estados del carro
├── agente.py            base común de los agentes
├── simulacion.py        bucle de ticks y armado del trace
├── cli.py               python -m harvest_sim.cli
├── servidor.py          API FastAPI para Unity (scripts/servidor.sh)
├── aprendizaje.py       despacho aprendido (M1): Q-learning y SARSA tabulares
├── fichas.py, unidades.py  fichas de máquinas y de precios con el origen de cada dato, y sus unidades (incluido MXN)
├── mapa/                KML a mapa (kml.py, pasadas.py, convertir.py), relieve (relieve.py), hileras (cobertura.py, dubins.py) y campo rectangular (rectangulo.py)
├── datos/               formato del log (2.1–2.5), métricas, campo, validador, tablas, experimentos, finanzas.py (pesos) y flota.py (recomendación)
└── telemetria.py        acceso de compatibilidad a datos/
viz/                     viewer.py (visor 2D), plots.py (gráficas), dashboard.py (dashboard HTML), dashboard_finanzas.py (costos y flota)
tools/                   validar_trace.py, correr_experimento.py, verificar_terreno.py, kml_a_mapa.py, entrenar_despacho.py,
                         exportar_traces_unity.py, generar_regresion_g.py, generar_trace_ejemplo.py, traces_ejemplo_22.py, traces_ejemplo_23.py,
                         recomendar_flota.py
scripts/                 correr_todos.sh, verificar_instalacion.sh, servidor.sh
tests/                   pruebas; tests/fixtures/ con los logs de ejemplo (2.1, 2.2 y 2.3)
docs/                    documentación (ver abajo)
web/                     dashboard web (Vite + React) sobre las corridas publicadas en Firestore (tools/publicar_firestore.py)
bot/                     bot de Telegram (fase 1), con su propio requirements.txt
runs/                    salidas de las corridas (no se versionan)
```

---

## Documentación

| Documento | Para qué |
|---|---|
| [`docs/manual_usuario.md`](docs/manual_usuario.md) | **Para usarlo:** cada herramienta (terminal, visor, dashboards, recomendación de flota, servidor, Unity y bot) con sus comandos, teclas y problemas comunes |
| [`docs/tutorial_bot_telegram.md`](docs/tutorial_bot_telegram.md) | Paso a paso para crear el bot en Telegram, configurarlo y probar cada comando |
| [`docs/estado_y_pendientes.md`](docs/estado_y_pendientes.md) | **Para continuar:** dónde quedó todo, cómo correrlo, forma de trabajo y pendientes en orden (M2–M12, propuestas de la retro, limitaciones) |
| [`docs/planes/`](docs/planes/) | Planes detallados (terreno, hileras, M1 en Unity, G realista, costos y flota, segunda entrega) y bitácora paso a paso |
| [`docs/guia_bot_telegram.md`](docs/guia_bot_telegram.md) | Guía para construir el bot de Telegram que controla la simulación: qué ofrece el servidor, estructura, fases, seguridad y pruebas |
| [`docs/planes/plan_tiempo_real.md`](docs/planes/plan_tiempo_real.md) | Plan de sesiones en tiempo real (M4): simulación por pasos, comandos, trace 2.6, WebSocket, bot y Unity |
| [`docs/resultados_finanzas.md`](docs/resultados_finanzas.md) | Costos, ganancia y recomendación de flota por tamaño de campo y plazo; supuestos y limitaciones |
| [`docs/temas_del_curso.md`](docs/temas_del_curso.md) | Cada tema del curso TC2008B (multiagentes y gráficas): dónde se usa, cómo y con qué resultado; lo que falta |
| [`docs/resultados_hileras.md`](docs/resultados_hileras.md) | Hileras reales y rutas de la industria (Fields2Cover, Dubins, A* con rumbo): G por celdas contra G por hileras |
| [`docs/resultados_terreno.md`](docs/resultados_terreno.md) | Resultados del campo real (escenario G): estrategias, factor de pendiente, R13 y compactación del suelo |
| [`docs/especificacion_terreno.md`](docs/especificacion_terreno.md) | Terreno real: KML a mapa, trace 2.3, reglas R12 y R13, relieve, zonas, escenario G y Unity; trace 2.4 y 2.5; costos y recomendación de flota (§16) |
| [`docs/especificacion_mejoras.md`](docs/especificacion_mejoras.md), [`docs/resultados_mejoras.md`](docs/resultados_mejoras.md) | Mejoras M1–M12: formulación y resultados |
| [`docs/plan_terreno.md`](docs/plan_terreno.md) | Hoja de ruta: terreno real (P0–P7), hileras (H0–H8), cierre (K1–K5) y mejoras (M1–M12), con su estado |
| [`docs/resultados_entrega2.md`](docs/resultados_entrega2.md) | Resultados de la segunda entrega: estrategias, incertidumbre, umbral, capacidad del carro, costo J, respuestas a la retro y limitaciones |
| [`docs/especificacion_segunda_entrega.md`](docs/especificacion_segunda_entrega.md) | Qué agrega la segunda entrega: varios agentes, obstáculos, subasta, despacho anticipado, aleatoriedad, combustible, costo J, trace 2.2 y servidor |
| [`docs/especificacion_primera_entrega.md`](docs/especificacion_primera_entrega.md) | Qué hace el sistema: mundo, reglas, agentes, mensajes, formato del log, métricas, pruebas y contrato entre módulos |
| [`docs/equipo/README.md`](docs/equipo/README.md) | Contrato de la entrega actual y una guía por persona (la primera entrega, en `docs/equipo/entrega1/`) |
| [`docs/plan_de_trabajo.md`](docs/plan_de_trabajo.md) | Reparto, cronograma y flujo de git |
| [`docs/decisiones.md`](docs/decisiones.md) | Cada decisión de diseño con sus alternativas |
| [`docs/ontologia.md`](docs/ontologia.md) | Clases de la ontología del curso, performativas y relación con IEEE 1872 / 1872.2 / 1873 / 7007 |
| [`docs/autoevaluacion.md`](docs/autoevaluacion.md) | El proyecto frente a los 8 criterios de la rúbrica |
| `docs/equipo/oswaldo/rutas.md`, `carro.md` | Explicación detallada de las rutas y del carro |
| `docs/equipo/carlos/mundo.md`, `docs/equipo/emilio/cosechadora.md` | El mundo y la cosechadora de la segunda entrega |

---

## Equipo

| Persona | Parte | Archivos |
|---|---|---|
| Carlos Arias | Mundo: configuración, mundo y simulación | `config.py`, `mundo.py`, `simulacion.py`, `config/escenario_*.json` |
| Oswaldo (StarLord133) | Rutas y carro | `rutas.py`, `carro.py` y sus pruebas |
| Emilio Moreno | Mensajes y cosechadora | `mensajes.py`, `cosechadora.py` y sus pruebas |
| Joel (JoelMEsc) | Datos: log, métricas, gráficas, validador y experimentos; arma el reporte | `datos/`, `viz/plots.py`, `tools/`, `config/experimentos/` y sus pruebas |
| Mario Giovanni (GioMax102) | Interfaz: visor, CLI y dashboard | `viz/viewer.py`, `viz/dashboard.py`, `cli.py` y sus pruebas |
| Ilan Narváez | Calidad: pruebas de integración, CI, scripts y autoevaluación | `test_config.py`, `test_mundo.py`, `test_integracion.py`, `.github/`, `scripts/` |

Flujo de trabajo: ramas personales → `development` por pull request → `main` para la entrega. El contrato entre módulos ([`docs/equipo/README.md`](docs/equipo/README.md) §3) no se cambia sin avisar y anotarlo en [`docs/decisiones.md`](docs/decisiones.md).
