# Plan: sesiones en tiempo real (servidor por WebSocket, bot y Unity)

> **Estado: propuesta (1 de diciembre de 2026).** Es la mejora **M4** (variables en tiempo real por WebSockets) de la hoja de ruta (`docs/plan_terreno.md`), con una parte de **M3** (fallas de comunicación) como comandos. Sobre ella se monta la fase 3 del bot (`docs/guia_bot_telegram.md`). Las decisiones de diseño se tomaron con Joel; están en la sección 2 y en `docs/decisiones.md`.
>
> **Se apoya en `docs/planes/plan_eventos_nivel1.md`** (Oswaldo, también propuesta). Ese plan define las averías y los obstáculos nuevos, programados o aleatorios desde la configuración: el estado `DESCOMPUESTO`, los eventos `AVERIA`, `REPARACION`, `OBSTACULO` y `RELEVO`, el mensaje `FALLA` y la entrada única `mundo.aplicar_evento(evento, tick)`. Deja como «nivel 2» que el usuario los meta mientras ve la simulación. **Este plan es ese nivel 2:** las fallas que manda el usuario usan la misma `aplicar_evento`, no un mecanismo propio. Lo nuevo aquí son las sesiones, el reloj, el WebSocket y los comandos que no son eventos (estrategia, pausa, velocidad).

## 1. Objetivo y «listo cuando»

Hoy una simulación se calcula completa y después se entrega su trace. El objetivo es que un usuario, desde Telegram o desde Unity:
- **abra una sesión** con un escenario o un campo generado;
- **la vea avanzar** tick por tick, a la velocidad que elija;
- **la controle mientras corre:** pausar, reanudar, cambiar la velocidad, cambiar la estrategia e inyectar fallas.

Todo debe quedar registrado de modo que la corrida se pueda **reproducir y validar** igual que hoy.

**Listo cuando:**
1. Desde el bot:
   - `/en_vivo escenario_g_real` abre una sesión y muestra el tick, el reloj, las toneladas y el ocio;
   - pausar, reanudar y la velocidad responden en menos de 1 s;
   - `/estrategia anticipada_plus` y `/averia carro_1 30` (30 min de campo) cambian la corrida a partir del tick siguiente.
2. Al terminar, la sesión entrega un trace (con la versión de D3) que pasa el validador. Correr `ejecutar(config, comandos=...)` con la misma seed y los comandos registrados da **exactamente el mismo trace**: la misma huella de ticks.
3. Hasta 4 sesiones a la vez sin frenar el servidor. La quinta se rechaza con un mensaje claro.
4. `tests/test_regresion.py` (A–F) y `tests/test_regresion_g.py` (G, G real) no cambian: sin comandos, todo sigue igual byte a byte.
5. Segunda etapa: Unity se conecta a la misma sesión, reproduce los ticks mientras llegan y muestra los comandos.

## 2. Decisiones (tomadas con Joel, 1 dic 2026)

| Decisión | Elegida | Alternativas descartadas |
|---|---|---|
| Dónde vive el bot | Carpeta `bot/` en este repo, con sus propias dependencias | Repo aparte: sin CI compartido y con cambios de API coordinados entre dos repos |
| Lenguaje del bot | Comandos primero; un modelo de lenguaje después, como opción | Modelo desde el inicio (costo y riesgo de inventar números); solo comandos |
| Transporte | **WebSocket**, en los dos sentidos: ticks hacia el cliente y comandos hacia el servidor | Consultas HTTP periódicas (no sirven para Unity fluido); Server-Sent Events (un solo sentido) |
| Comandos | Pausar, reanudar, velocidad, cambiar estrategia e inyectar fallas | Agregar o quitar máquinas, que queda para después: cambia zonas, bases y contratos a mitad de la corrida |
| Sesiones a la vez | Varias, con tope (4 por defecto, configurable) | Una sola; sin límite (satura la máquina) |
| Registro de comandos | Eventos en el trace (versión 2.6, coordinada con el plan de eventos; ver D3) | Un log aparte del servidor: la corrida no se podría reproducir ni validar solo con el trace |
| Unity en vivo | Sí, en una segunda etapa; el contrato se diseña pensando en él desde el inicio | Desde la primera etapa (dos clientes nuevos a la vez); nunca |
| Escenarios | Todos; las pruebas y la demo empiezan con G real y un campo generado de 6 ha | Solo G real y campos generados |

## 3. Estado inicial (revisado en el código el 1 de diciembre de 2026)

| Pieza | Hoy | Qué falta |
|---|---|---|
| Bucle | `simulacion.ejecutar(config)`: un solo `for tick in range(...)` que arma el trace y calcula las métricas al final | Partirlo en una clase que avance un tick a la vez y deje ver el estado entre ticks |
| Política | `Config` es inmutable (`frozen=True`), pero `config.politica` es un diccionario que los agentes releen en cada tick (`Cosechadora._politica`, `Carro._politica`) | Cambiar la estrategia es actualizar ese diccionario al inicio de un tick, y registrarlo |
| Mensajes | `Buzon(azar, probabilidad, maximo)` retrasa mensajes al azar (incertidumbre de la segunda entrega); no los pierde | Cambiar el retraso a mitad de la corrida; perder mensajes (M3) |
| Máquinas | No hay averías | Las da `plan_eventos_nivel1.md` (fases E1–E3): estado `DESCOMPUESTO`, `mundo.aplicar_evento` y mensaje `FALLA` |
| Trace | Versiones 2.1 a 2.5, condicionales; se arma completo con `TraceBuilder` | `plan_eventos_nivel1.md` ya reserva la versión 2.6 para sus eventos; este plan agrega el evento `COMANDO` (ver D3) |
| Servidor | FastAPI síncrono; las recomendaciones van en un hilo y una cola | Sesiones en procesos, el reloj de cada sesión y la ruta WebSocket |
| Dependencias | `uvicorn==0.32.1` sin `websockets` instalado (uvicorn lo necesita para servir WebSocket) | Agregar `websockets` fijado a `requirements.txt` |
| Velocidad medida | `anticipada_plus`: A, ~4 500 ticks/s; G, ~270; G real, ~180 (cada tick es 1.44 s de campo; medido después de #64); 100 ha, ~120 | Velocidad por defecto y su tope |

**Qué velocidades caben:** en G real, el tiempo real (×1) son 0.7 ticks/s. Con ~180 ticks/s de cálculo, la sesión puede ir unas 250 veces más rápido que el campo. La velocidad por defecto será ×60 (42 ticks/s, una hora de campo por minuto). La máxima es «lo más rápido posible», limitada por el cálculo.

## 4. Diseño

### D1. La simulación por pasos (`Simulacion`)

`simulacion.py` gana una clase:
- `Simulacion(config, despachador=None, comandos=None)` hace todo lo que hoy hace `ejecutar` antes del bucle: el mundo, los agentes, el buzón y el tick 0.
- `paso() -> dict` avanza un tick y devuelve lo mismo que se agrega al trace, `{"tick", "agentes", "cambios", "checksum"}`.
- `terminada`: la condición de `_terminado` o el límite de ticks.
- `trace() -> dict` arma el trace y las métricas, igual que hoy.

`ejecutar(config)` queda como `Simulacion(config)`, avanzando hasta terminar y devolviendo `trace()`. **La regresión exige el mismo trace byte a byte.** Es el primer paso, y no se sigue hasta que pase.

### D2. Comandos

Los comandos que cambian el resultado se aplican **al inicio del tick siguiente**, antes de entregar los mensajes. Así la corrida no depende de en qué milisegundo llegó el comando, solo de su tick.

| Comando | Parámetros | Efecto | ¿Cambia el resultado? |
|---|---|---|---|
| `pausar`, `reanudar` | — | El reloj de la sesión se detiene o sigue | No; no se registra |
| `velocidad` | `ticks_por_s` o `factor` (×1 = tiempo real con `segundos_por_tick`) | El ritmo del reloj | No; no se registra |
| `estrategia` | `nombre`: una de las 4 de coordinación | `config.politica.update(...)` con los cambios de esa estrategia | Sí. Las aprendidas no se permiten, porque necesitan su tabla desde el tick 0 |
| `averia` | `agente`, `duracion` (ticks, o `duracion_s` con tiempo real) | `mundo.aplicar_evento({"tipo": "averia", ...})` de `plan_eventos_nivel1.md`: `DESCOMPUESTO`, `FALLA` a quien tenía contrato y reparación al terminar | Sí |
| `obstaculo` | `celdas`, `duracion` (`null` = permanente), `causa` | `mundo.aplicar_evento({"tipo": "obstaculo", ...})` del mismo plan | Sí |
| `falla_mensajes` | `probabilidad`, `maximo` (retraso) y `perdida` (probabilidad de perder), `ticks` | Cambia el buzón por ese tiempo; es propio de este plan, porque `plan_eventos_nivel1.md` no cubre mensajes | Sí (parte de M3) |

- **Comando inválido** (agente que no existe, estrategia aprendida, parámetro fuera de rango): se rechaza con un mensaje y **no se registra**.
- **Comandos repetidos:** dos fallas sobre la misma máquina se encadenan (la segunda extiende la primera). Queda documentado y con prueba.

### D3. Trace: el evento `COMANDO`

- **Evento `COMANDO`:** `{"tipo": "COMANDO", "comando", "parametros", "origen"}`.
  - Va en el tick en que se aplica.
  - `origen` es `"bot"`, `"unity"` o `"api"`. No se guarda el chat ni el usuario.
  - Una avería o un obstáculo pedidos por el usuario generan, además del `COMANDO`, los eventos del plan de eventos (`AVERIA`, `OBSTACULO`…), con `causa: "usuario"`.
- **Versión:** `plan_eventos_nivel1.md` reserva la 2.6 para sus eventos. Lo que se implemente primero fija la 2.6. Si los eventos ya salieron, `COMANDO` se suma a la 2.6 si todavía no hay traces 2.6 publicados para Unity; si ya los hay, entra como 2.7. Se decide en el PR que llegue segundo y se anota en decisiones. Sigue siendo condicional: sin comandos, el trace sale con la versión de siempre.
- **El validador** conoce `COMANDO` y su forma, y revisa que cada `COMANDO` de avería u obstáculo tenga su evento correspondiente en el mismo tick.
- **Reproducción:** la configuración guarda lo que pidió el usuario, de modo que `ejecutar` lo repita igual.
  - Las averías y los obstáculos van a `eventos.programados` (la sección del plan de eventos), con su tick y `causa: "usuario"`.
  - La estrategia y las fallas de mensajes van a una sección opcional `comandos: [{"tick", "comando", "parametros"}]`.
  - Desde un trace se reconstruyen las dos listas con sus eventos, y `tools/validar_trace.py --reproducir` comprueba que el trace se repite.

### D4. Sesiones

- **Un proceso por sesión** (`multiprocessing` con `spawn`, como `datos.flota.simular`). El proceso tiene su `Simulacion`, su reloj y dos colas: comandos de entrada y ticks de salida. Si una sesión se traba o falla, no tumba al servidor.
- **El reloj** avanza un tick cada `1 / ticks_por_s` segundos. Si el cálculo es más lento que el reloj, se va «lo más rápido posible» y se avisa en el estado.
- **Tope de 4 sesiones,** configurable con `HARVEST_SESIONES_MAX`. La quinta recibe 429 con «hay 4 sesiones abiertas; cierra una». Las recomendaciones de flota siguen en su propia fila.
- **Fin de una sesión:**
  - **Al terminar la corrida:** la sesión guarda su trace y se puede descargar durante un tiempo. El servidor guarda los últimos 8 traces en memoria; ese número se anota en decisiones.
  - **Por inactividad:** se cierra si nadie la mira durante 10 min.
  - **Al apagar el servidor:** se cierran todas y se terminan sus procesos (sin procesos zombis).
- **Varios observadores por sesión:** el bot y Unity pueden mirar la misma. El que se conecta tarde recibe primero la cabecera y el estado actual, y después los ticks nuevos.

### D5. Rutas y protocolo

**REST:**

| Ruta | Cuerpo y respuesta |
|---|---|
| `POST /api/sesiones` | `{"escenario"}` o `{"campo", "cosechadoras", "carros"}`, más `estrategia`, `seed` y `factor` → 201 `{"id", "ws": "/ws/sesiones/{id}"}`; 429 si se llegó al tope |
| `GET /api/sesiones` | Lista de sesiones: `id`, escenario, tick, estado (`corriendo`, `pausada` o `terminada`) y observadores |
| `GET /api/sesiones/{id}` | Estado de una sesión, sin abrir el WebSocket (sirve al bot para consultas simples) |
| `POST /api/sesiones/{id}/comandos` | Un comando por HTTP, para clientes sin WebSocket → `{"aplicado_en_tick"}` o 422 |
| `GET /api/sesiones/{id}/trace` | El trace al terminar (con la versión nueva si hubo comandos) |
| `DELETE /api/sesiones/{id}` | Cierra la sesión |

**WebSocket `/ws/sesiones/{id}`** (JSON, un mensaje por línea lógica).

Del servidor al cliente:

| `tipo` | Contenido |
|---|---|
| `cabecera` | `schema_version`, `config`, `mundo` y `agentes`: lo mismo que el inicio de un trace. Unity arma con esto su `TraceData` |
| `tick` | `{"tick", "agentes", "cambios", "checksum"}`, igual que un elemento de `trace["ticks"]` |
| `estado` | `pausada`, `ticks_por_s`, `factor` y si va «lo más rápido posible»; se manda al cambiar |
| `comando` | Confirmación: `{"comando", "aplicado_en_tick"}`, o `{"error"}` si se rechazó |
| `fin` | `metricas`, y la liga a `/api/sesiones/{id}/trace` y a `/dashboard/…` |
| `error` | La sesión falló; mensaje legible |

Del cliente al servidor: `{"tipo": "comando", "comando", "parametros", "origen"}`.

- **Velocidad de envío:** el servidor no manda más de ~20 mensajes por segundo por observador. Si la sesión va más rápido, agrupa los ticks en un mensaje `ticks` (una lista). El bot no necesita cada tick; Unity sí, pero los puede recibir agrupados.
- **Seguridad:** la misma que el resto del servidor. Solo escucha en `127.0.0.1`, con CORS para orígenes locales. Abrirlo a la red es la mejora M6.

### D6. Unity (segunda etapa)

- `TraceClient` abre el WebSocket con `System.Net.WebSockets.ClientWebSocket`, que viene con .NET; no hace falta un paquete.
- Con la `cabecera` crea el `TraceData`, y agrega cada `tick` a sus cambios.
- `TracePlayback` aprende a crecer: hoy supone el trace completo, y con una sesión `TotalTicks` aumenta mientras llegan ticks. La línea de tiempo se estira y la reproducción sigue el último tick, salvo que el usuario retroceda.
- Panel «En vivo»: pausar, velocidad, estrategia y fallas mandan comandos. Un `COMANDO` se ve con una marca en la línea de tiempo. Las averías y los obstáculos se dibujan como lo pida la fase E7 del plan de eventos (estado `DESCOMPUESTO` con un ícono, obstáculos que aparecen y desaparecen).
- `TraceLoader` acepta la versión de los eventos y de `COMANDO` (D3).

## 5. Pasos

| Paso | Qué | Listo cuando |
|---|---|---|
| T0 | `Simulacion` por pasos; `ejecutar` la usa | Regresión de A–F y de G, y la huella de G real, idénticas; prueba de que `paso()` devuelve lo mismo que el trace |
| T1 | Comandos fuera de línea: sección `config.comandos`, estrategia a mitad de la corrida y evento `COMANDO` | Con un comando de estrategia en el tick 300 de G real, la corrida valida con la versión nueva (D3), y repetirla con la misma lista da la misma huella; sin comandos, nada cambia |
| T2 | Averías y obstáculos como comandos (sobre `mundo.aplicar_evento`), más las fallas de mensajes (retraso, pérdida). **Necesita las fases E1, E2 y E5 de `plan_eventos_nivel1.md`;** si no están, se hacen primero con ese plan | Una avería pedida en el tick t queda igual que una programada en `eventos` en ese tick (misma huella); los mensajes perdidos no llegan; G real con una avería pedida termina y entrega el 100 % |
| T3 | Sesiones en proceso: reloj, pausa, velocidad, tope y cierre | Pruebas sin red: una sesión de 6 ha avanza, se pausa, cambia de velocidad y termina; la quinta sesión se rechaza; al cerrar no quedan procesos |
| T4 | Rutas REST y WebSocket | `TestClient.websocket_connect` recibe la cabecera, los ticks y el fin; un comando por WebSocket y otro por POST se aplican en el tick siguiente; un observador tardío recibe la cabecera y el estado; `websockets` en `requirements.txt`; revisión en vivo con uvicorn |
| T5 | Bot, fase 3 (`docs/guia_bot_telegram.md`) | `/en_vivo`, botones de pausa y velocidad, `/estrategia`, `/averia` y `/obstaculo`, con un mensaje que se va editando; pruebas con un servidor falso |
| T6 | Unity en vivo (segunda etapa) | EditMode: armar el `TraceData` desde mensajes y agregar ticks; PlayMode: una sesión real de 6 ha que se reproduce mientras llega (se omite sin servidor); captura |
| T7 | Resultados y documentación | Especificación (`COMANDO` en el trace, rutas y protocolo), README, decisiones y una corrida de ejemplo con comandos y su reproducción |

T0 a T4 se hacen en orden, porque cada uno se apoya en el anterior. T5 y T6 se pueden hacer en paralelo una vez que T4 esté fusionado.

## 6. Pruebas (resumen)

- **Regresión intacta en cada paso:** `test_regresion.py`, `test_regresion_g.py` (incluye G real) y `tests/test_campo_grande.py`.
- **Reproducibilidad:** con la misma `config`, seed y comandos sale la misma huella de ticks, en G real y en un campo generado.
- **Comandos:** un caso por comando y uno por cada rechazo (agente desconocido, estrategia aprendida, parámetro fuera de rango).
- **Servidor:** sesiones con un simulador falso y rápido, para que el CI no tarde; la prueba con la simulación real se hace con 6 ha.
- **Unity:** EditMode con mensajes fijos y PlayMode de punta a punta, que se omite sin servidor.

## 7. Riesgos

| Riesgo | Qué se hace |
|---|---|
| Cambiar la estrategia a mitad de un contrato deja a un carro con un servicio que la nueva política no habría aceptado | Los contratos en curso se respetan; la estrategia nueva rige para las llamadas siguientes. Hay una prueba de que la corrida termina con el 100 % entregado |
| Partir `ejecutar` cambia un detalle del orden y la regresión falla | T0 no se fusiona sin la huella idéntica; se compara tick por tick para encontrar el primero distinto |
| Una avería larga atasca a los demás (por ejemplo, un carro averiado en un pasillo de una celda) | Lo resuelve el plan de eventos (`DESCOMPUESTO` cuenta como quieta y `FALLA` libera los contratos). Con `real`, además, las reglas de cesión de F2 resuelven carros de frente; sin `real` no existen. Se prueba en un pasillo, con y sin `real` |
| Los dos planes cambian `simulacion.py` (el programador de eventos de E1 y la `Simulacion` por pasos de T0) | El que llegue segundo hace el merge sobre el otro. Lo más limpio es que T0 vaya primero, porque el programador de E1 es una llamada al inicio de `paso()`. Se coordina antes de empezar |
| El reloj no alcanza en campos grandes (100 ha, ~120 ticks/s) | La velocidad máxima es «lo más rápido posible», avisada en el estado; la sesión nunca se salta ticks |
| Procesos zombis o colas llenas si un cliente se desconecta | Las sesiones sin observadores se cierran a los 10 min; el servidor termina todos los procesos al apagarse; hay prueba |
| Unity recibe demasiados mensajes | El servidor agrupa ticks (D5); Unity aplica todos los de un cuadro de una vez |
| Agregar `websockets` cambia algo en el CI | Versión fijada y revisada en el PR de T4 |

## 8. Qué no incluye (por ahora)

- **Agregar o quitar máquinas a mitad de la corrida:** decisión de Joel; queda como mejora futura.
- **Abrir el servidor a internet** (webhook de Telegram, túnel): es M6.
- **Guardar las sesiones en disco** para sobrevivir a un reinicio: se pierden, como las recomendaciones.
- **Varios usuarios mandando comandos contradictorios a la vez:** se aplican en orden de llegada, cada uno en su tick, y quedan registrados con su `origen`.
