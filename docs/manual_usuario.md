# Manual de usuario de harvest_sim

> Para quien quiere **usar** el proyecto: correr simulaciones, ver los resultados, pedir una recomendación de flota y reproducir todo en 3D o desde Telegram.
>
> - Cómo está hecho por dentro: [`especificacion_primera_entrega.md`](especificacion_primera_entrega.md), [`especificacion_segunda_entrega.md`](especificacion_segunda_entrega.md) y [`especificacion_terreno.md`](especificacion_terreno.md).
> - Para seguir desarrollando: [`estado_y_pendientes.md`](estado_y_pendientes.md).
>
> Verificado el 2 de diciembre de 2026 con `development` de harvest_sim y `dev` de harvest-simu-visualization. Actualizado el 3 de diciembre para la presentación final: los dos repositorios están en `main` (etiqueta `v1.0-final`).

## 1. Qué hace

harvest_sim simula la cosecha de maíz con varios agentes:
- las **cosechadoras** recorren el campo;
- cuando están por llenarse, piden un **carro**, que recibe el grano y lo lleva a la **bodega**.

La simulación escribe un archivo por corrida, el **trace** (`trace.json`). Todo lo demás solo lee ese archivo: métricas, gráficas, dashboards, el visor 2D, Unity y el bot.

| Quiero… | Uso | Sección |
|---|---|---|
| Correr un escenario y ver sus métricas | La terminal (`harvest_sim.cli`) | [3](#3-simular-desde-la-terminal) |
| Ver la corrida en 2D | `viz/viewer.py` | [4.1](#41-visor-2d) |
| Ver todos los resultados en una página | `scripts/correr_todos.sh` y `runs/dashboard.html` | [4.3](#43-dashboard-de-resultados) |
| Saber cuántas máquinas rentar y cuánto se gana | `tools/recomendar_flota.py` y el dashboard en pesos | [5](#5-costos-y-recomendación-de-flota) |
| Ver la corrida en 3D | El servidor y Unity | [6](#6-servidor) y [7](#7-unity-3d) |
| Pedir corridas desde el celular | El bot de Telegram | [8](#8-bot-de-telegram) |

## 2. Instalación

Requiere **Python 3.12**. Desde la carpeta `harvest_sim`:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

Cada terminal nueva necesita `source .venv/bin/activate` antes de los comandos de este manual.

Para comprobar la instalación desde cero en una carpeta temporal, corre `bash scripts/verificar_instalacion.sh`.

## 3. Simular desde la terminal

```bash
python -m harvest_sim.cli config/escenario_g_real.json --estrategia anticipada_plus --seed 0
```

- **Qué escribe:** `runs/<escenario>/trace.json` y las gráficas de la corrida en la misma carpeta.
- **Opciones:**
  - `--salida CARPETA` escribe en `CARPETA/<escenario>/`;
  - `--sin-plots` omite las gráficas;
  - `--silencioso` y `--detallado` controlan cuánto se imprime.
- **Reproducible:** el mismo escenario con la misma `--seed` da siempre el mismo trace, byte a byte.

### 3.1 Escenarios

Están en `config/`. Los títulos son los que muestran Unity y el bot (`config/catalogo_escenarios.json`).

| Archivo | Título | Tarda (aprox.) |
|---|---|---|
| `escenario_g_real.json` | **El Pueblito · máquinas reales** (el recomendado: campo real de 25.5 ha, máquinas John Deere y Kinze, reloj en horas, grano en toneladas) | ~40 s |
| `escenario_g_real_incertidumbre.json` | El Pueblito · máquinas reales con imprevistos | ~30 s |
| `escenario_medio_circulo.json` | Campo de pivote (medio círculo) · máquinas reales (14.5 ha en dos lotes, con la configuración final: hileras, velocidad por suelo y descarga en marcha) | ~8 s |
| `escenario_g.json` | El Pueblito · cuadrícula simple | ~6 s |
| `escenario_g_hileras.json` | El Pueblito · con hileras y vueltas | ~5 s |
| `escenario_g_en_marcha.json` | El Pueblito · hileras y descarga en marcha | ~5 s |
| `escenario_g_incertidumbre.json` | El Pueblito · cuadrícula con imprevistos | ~8 s |
| `escenario_a.json` … `escenario_f.json` | Escenarios de prueba de las entregas 1 y 2 (campos chicos, obstáculos, combustible) | ~1 s |

### 3.2 Estrategias (`--estrategia`)

| Nombre | Qué hace |
|---|---|
| `anticipada_plus` | **Recomendada.** La cosechadora pide carro al 70 %, los carros compiten en una subasta y el ganador va directo desde la bodega |
| `anticipada` | Igual, pero el carro vuelve a su base después de descargar |
| `subasta` | La cosechadora pide al llenarse y gana el carro que llega antes (Contract Net) |
| `base` | La cosechadora avisa ya llena y sale su carro asignado (línea base de la primera entrega) |
| `qlearning`, `sarsa` | Una tabla aprendida decide cuándo pedir carro (solo en los escenarios con tabla entrenada) |

### 3.3 Métricas que se imprimen

| Métrica | Qué es |
|---|---|
| `tiempo_completacion` | Cuánto tarda la cosecha completa. En G realista también va en horas (`tiempo_completacion_h`) |
| `tiempo_ocioso_total` | Tiempo que las cosechadoras pasan llenas esperando un carro: la métrica principal del reto |
| `grano_total_entregado` | El grano depositado en la bodega. En G realista va en kg, y `toneladas_entregadas` en t |
| `combustible_usado` | El diésel gastado. En G realista va en litros |
| `costo_total` | El costo J que suma, con pesos, tiempo, ocio, distancia, combustible, colisiones y restricciones, para comparar estrategias (`costo` trae cada término y sus pesos) |

Por ejemplo, G real con `anticipada_plus` y seed 0 cosecha 25.5 ha en **2.58 h** y entrega **114.8 t**. Los resultados completos están en [`resultados_g_real.md`](resultados_g_real.md).

Para revisar que un trace cumple el contrato:

```bash
python tools/validar_trace.py runs/escenario_g_real/trace.json   # imprime OK o cada error con su tick
```

## 4. Ver los resultados

### 4.1 Visor 2D

```bash
python viz/viewer.py runs/escenario_a/trace.json
```

| Tecla | Acción |
|---|---|
| `Espacio` | Pausa o reanuda |
| Flechas | Avanzan o retroceden un tick |
| `Inicio` / `Fin` | Van al principio o al final |
| `+` / `-` | Cambian la velocidad |
| `Esc` | Sale |

Para guardar cuadros PNG sin abrir ventana, usa `--guardar-cuadros CARPETA --cada 10`.

### 4.2 Gráficas

`python viz/plots.py runs/escenario_a/trace.json` genera las gráficas de una corrida. Con varios traces de escenarios distintos, hasta 6, también genera la comparación. Para incluir más, usa `--sin-comparacion`.

### 4.3 Dashboard de resultados

```bash
bash scripts/correr_todos.sh     # simula A–G, valida, grafica, corre los experimentos y arma el dashboard
```

Al terminar, abre **`runs/dashboard.html`** en el navegador. Tiene tres paneles:
- **entorno:** cuadros del visor;
- **indicadores:** métricas y gráficas de cada escenario;
- **experimental:** comparación, mapas de calor y sensibilidad.

Las imágenes van incrustadas, así que el archivo se puede compartir solo.

## 5. Costos y recomendación de flota

¿Cuántas cosechadoras y carros le conviene rentar al dueño de un campo, según lo que gana y el plazo que tiene?

```bash
python tools/recomendar_flota.py --largo 300 --ancho 200 --plazo-dias 1 --salida runs/flota.json
python viz/dashboard_finanzas.py --recomendacion runs/flota.json --salida runs/flota.html
```

- **`--largo` y `--ancho`:** el campo rectangular, en metros. El lado más corto mide al menos 60 m y el campo hasta 200 ha.
- **`--plazo-dias`:** el plazo, en días de cosecha (opcional). Una flota que no termina a tiempo queda fuera.
- **La salida:** la flota recomendada, la ganancia de cada flota con su intervalo de confianza del 95 % y si la recomendación cambia cuando un precio sube o baja 20 %.
- **El HTML:** muestra lo mismo con gráficas y el origen de cada precio.
- **Precios:** `config/precios/mexico_2026.json`, cada uno con su fuente o su supuesto.

| Campo | Tarda (aprox., 2 dic 2026) |
|---|---|
| 300 × 200 m (6 ha) | ~5 s |
| 25 ha | ~1 min |
| 100 ha | ~25 min |
| 200 ha | ~85 min |

Para una sola flota, sin recomendación, está `POST /api/economia` (sección 6) o `/campo` en el bot. Los resultados y sus supuestos están en [`resultados_finanzas.md`](resultados_finanzas.md).

## 6. Servidor

El servidor es lo que usan Unity y el bot:

```bash
bash scripts/servidor.sh                # http://127.0.0.1:8000 ; documentación interactiva en /docs
PUERTO=9000 bash scripts/servidor.sh    # otro puerto
bash scripts/servidor.sh --ejemplo      # traces de ejemplo, sin simular (para probar clientes)
```

| Ruta | Para qué |
|---|---|
| `GET /api/salud` | Comprobar que responde |
| `GET /api/escenarios` | Escenarios, estrategias, títulos y descripciones |
| `GET /api/escenarios/{nombre}/trace?estrategia=&seed=` | Correr un escenario y devolver su trace |
| `GET /api/campos/limites` | Límites de un campo nuevo: lado mínimo, hectáreas, flota y plazo |
| `POST /api/simulaciones` | Simular un escenario con cambios, o un campo nuevo con su flota |
| `POST /api/economia` | Costos y ganancia en pesos de una corrida |
| `POST /api/recomendaciones` y `GET /api/recomendaciones/{id}` | Recomendación de flota en segundo plano: una a la vez, en orden de llegada, con avance |
| `POST /api/flota_por_plazo` | Mapas reales: la flota de mayor ganancia que cosecha todo antes del plazo (`plazo_dias`, de 8 h de trabajo, o `limite_h`), verificada simulando. Devuelve los `cambios` para pedir su trace a `/api/simulaciones` |
| `GET /dashboard/simulacion?…` y `GET /dashboard/{id}` | Dashboard en pesos de una simulación o de una recomendación |

El servidor guarda las recomendaciones en memoria: si se reinicia, se pierden.

## 7. Unity (3D)

Proyecto aparte: [`harvest-simu-visualization`](https://github.com/GioMax102/harvest-simu-visualization) (Unity **6000.3.7f1**, URP). Usa la rama `main`, que trae todo: cámaras, modo noche, minimapa, rocas escaneadas y filtros de visualización.

### 7.1 Abrir y reproducir

1. Levanta el servidor (sección 6).
2. En Unity Hub, abre el proyecto con Unity 6000.3.7f1. La primera importación tarda.
3. Abre la escena `Assets/Scenes/HarvestPlayback.unity` y pulsa **Play**.
4. En la barra superior, elige el **escenario** y la **estrategia** y pulsa **Simular**:
   - el recomendado, «El Pueblito · máquinas reales», ya viene elegido;
   - la pestaña **Escenario** del panel lateral explica qué es, cuánto tarda y si la semilla cambia el resultado;
   - el panel va en pestañas: **Escenario**, **Agentes** (tarjetas de cada vehículo), **Campo** (avance y resultados), **Eventos** y **Leyenda**.
5. Sin servidor, el HUD avisa y reproduce el trace local de G real que trae la escena.

### 7.2 Campo nuevo y recomendación

El botón **Campo nuevo** abre un panel:

| Botón | Qué hace |
|---|---|
| **Simular** | Simula el campo con la flota elegida y lo reproduce |
| **Recomendar flota** | Pide la recomendación y muestra el avance |
| **Reproducir recomendada** | Simula la flota recomendada |
| **Dashboard** | Abre en el navegador los costos y la comparación de flotas |

Los datos del panel son el largo y el ancho (m), el plazo en días (vacío = sin plazo), las cosechadoras y los carros.

### 7.2.1 Plazo para cosechar en los mapas reales

Con «El Pueblito · máquinas reales» o «Campo de pivote (medio círculo) · máquinas reales» elegido, la pestaña **Escenario** del panel lateral muestra **Plazo para cosechar**: el tiempo que hay antes de que el grano se eche a perder.

1. Escribe el plazo: `2 semanas`, `14 días` o `14` (sin unidad son días), hasta 30 días. Cada día son 8 h de trabajo (la jornada del escenario): 2 semanas son 112 h. También acepta horas de trabajo: `5 h`, `1:30`.
2. Pulsa **Simular**:
   - el servidor estima cuánto tardaría cada flota (hasta 4 cosechadoras y 3 carros);
   - elige la de mayor ganancia que termina dentro del plazo (resta la renta y el grano que se pierde por cada día de retraso);
   - la verifica simulando; si se pasó, prueba otra (hasta 3 corridas).
3. Unity reproduce esa flota. Debajo del plazo dice cuál fue, en cuánto y en qué día terminó, y su ganancia. Si ninguna alcanza, avisa y reproduce la más rápida que probó.

**Ojo con estos dos mapas:** son chicos para estas máquinas. Hasta 1 cosechadora y 1 carro terminan el primer día (El Pueblito en 5 h, el medio círculo en 2.4 h), así que un plazo de días nunca obliga a rentar más. El panel lo dice, y se elige la flota de mayor ganancia: con renta por hora, 2+1 termina en la mitad del tiempo y cuesta casi lo mismo que 1+1. El plazo solo cambia la flota cuando es de horas, por ejemplo «3 h».

El Pueblito tarda de 40 s a 2 min por corrida; el medio círculo, de 10 a 30 s. Con el campo vacío se usa la flota del escenario (2+2).

![Plazo para cosechar en Unity](figuras/finanzas/unity_plazo_para_cosechar.jpg)

### 7.3 Controles

| Tecla | Acción |
|---|---|
| `H` o `F1` | Muestra u oculta la ayuda con todos los controles |
| `Espacio` | Reproduce o pausa |
| `,` y `.` | Retroceden o avanzan un tick |
| `Inicio` / `Fin` | Van a los extremos |
| `1`–`7` | Cámaras: libre, orbital, cenital, seguir, dron, primera persona y tour cinematográfico |
| `C` / `Tab` | Siguiente cámara / siguiente vehículo |
| `F` | Encuadra el campo |
| `WASD`, `Q`/`E`, `Shift` | Mover, bajar o subir y rápido (cámara libre) |
| Clic derecho y rueda | Mirar y acercar |
| `M` | Muestra u oculta el minimapa |
| `N` | Modo noche |
| `V` | Filtros de visualización (7.4) |

- **Velocidad:** se elige en el panel: 1, 4, 8, 16, 32, 64 o 128 ticks/s. Las dos últimas sirven para G realista.
- **Seguir una máquina:** clic sobre el vehículo o sobre su tarjeta.

### 7.4 Filtros de visualización (accesibilidad)

La tecla `V` abre un panel de accesibilidad. Afecta a toda la escena, incluido el minimapa, y los ajustes se guardan entre sesiones.
- **Ajustes:** brillo, contraste, saturación (hasta escala de grises), invertir colores, ayuda para daltonismo (protanopía, deuteranopía y tritanopía) y tamaño de la interfaz.
- **Atajos:** «Normal» y «Alto contraste».

## 8. Bot de Telegram

El bot pide corridas al servidor y responde en Telegram. No calcula nada por su cuenta. El tutorial paso a paso, con capturas de BotFather, está en [`tutorial_bot_telegram.md`](tutorial_bot_telegram.md).

1. Crea el bot con `@BotFather` (`/newbot`) y copia el token. Tu `chat_id` lo da `@userinfobot`.
2. Instala el bot en su propio entorno:

   ```bash
   cd bot
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env    # llena TELEGRAM_TOKEN, HARVEST_URL y CHATS_PERMITIDOS
   ```

3. En una terminal, `bash scripts/servidor.sh` desde la raíz. En otra, `python -m harvest_bot` desde `bot/`.

| Comando | Qué hace |
|---|---|
| `/estado` | Comprueba el servidor |
| `/escenarios` | Lista los escenarios con botones para correrlos |
| `/correr escenario_g_real anticipada_plus 0` | Corre un escenario y resume sus métricas |
| `/campo 300 200 1 1` | Simula un campo con su flota, da los costos en pesos y adjunta el dashboard (HTML que abre sin el servidor) |
| `/recomendar 300 200 1` | Recomienda la flota; edita un mensaje con el avance y al final adjunta el dashboard |
| `/ayuda` | Todos los comandos con ejemplos |

El bot solo responde a los chats de `CHATS_PERMITIDOS`.

## 9. Problemas comunes

| Síntoma | Qué hacer |
|---|---|
| `ModuleNotFoundError: harvest_sim` | Activa el entorno (`source .venv/bin/activate`) y corre `pip install -e .` |
| Unity dice que no hay servidor | Revisa que `bash scripts/servidor.sh` siga corriendo y que `http://127.0.0.1:8000/api/salud` responda. Mientras tanto, Unity reproduce el trace local |
| `address already in use` al levantar el servidor | Ya hay uno corriendo; ciérralo o usa `PUERTO=9000` (y cambia la URL en Unity o en `bot/.env`) |
| Una recomendación «se perdió» | El servidor se reinició; las recomendaciones viven en memoria. Pídela de nuevo |
| El bot responde «Este chat no está autorizado» | Copia el `chat_id` que viene en ese mensaje a `CHATS_PERMITIDOS` en `bot/.env` y reinicia el bot |
| `400`/`422` al pedir un campo | El lado más corto mide al menos 60 m y el campo no pasa de 200 ha; flota de 1 a 4 cosechadoras y de 1 a 4 carros. En campos muy angostos (menos de ~96 m de largo) la flota grande no cabe en el patio |
