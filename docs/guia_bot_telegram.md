# Guía: bot de Telegram para controlar la simulación

> Para quien construya el bot. Decisiones tomadas con Joel el 1 de diciembre de 2026 (`docs/decisiones.md`):
> - el código va en la carpeta `bot/` de este repo;
> - primero comandos y después, como opción, un modelo de lenguaje;
> - el tiempo real va por WebSocket y tiene su propio plan: `docs/planes/plan_tiempo_real.md`.

## 1. La regla principal: el bot no decide nada

En este proyecto **la simulación de Python es la única fuente de verdad**. Produce un `trace.json`, y todo lo demás solo lo lee: Unity, el visor, el dashboard y el servidor.

El bot entra en esa misma categoría: **pide cosas al servidor y muestra lo que contesta**.
- Nunca calcula rutas, costos ni flotas.
- Nunca inventa ni redondea a su gusto un número que debería venir de la API.
- Si el bot dice «te conviene 2+2», ese dato salió de `GET /api/recomendaciones/{id}`.

## 2. Qué ofrece el servidor hoy

Arranque, desde la raíz del repo y con el entorno activo:

```bash
bash scripts/servidor.sh          # http://127.0.0.1:8000; documentación interactiva en /docs
```

| Para qué | Ruta | Notas |
|---|---|---|
| ¿Está vivo? | `GET /api/salud` | `{"estado": "ok", "schema_version", "simulador"}` |
| Escenarios y estrategias | `GET /api/escenarios` | Las estrategias aprendidas (`qlearning`, `sarsa`) aparecen solo donde hay tabla |
| Correr un escenario | `GET /api/escenarios/{nombre}/trace?seed=&estrategia=` | Devuelve el trace completo (de A a G real) |
| Simular un campo propio | `POST /api/simulaciones` con `{"campo": {"largo_m", "ancho_m"}, "cosechadoras", "carros", "seed"}` | Máquinas reales; `anticipada_plus` por defecto |
| Costos en pesos de esa corrida | `POST /api/economia` (el mismo cuerpo, más `"modo": "hora"`) | Días, costo, ganancia, utilidad, equilibrio; sale de la caché, no vuelve a simular |
| Qué se puede pedir | `GET /api/campos/limites` | Lado mínimo de 60 m, hasta 200 ha, hasta 4 cosechadoras y 4 carros, plazo de 1 a 30 días, jornada de 10 h |
| Recomendar flota | `POST /api/recomendaciones` con `{"campo", "plazo_dias"}` → `{"id", "estado": "en_fila"}` | Corre en segundo plano |
| Avance y resultado | `GET /api/recomendaciones/{id}` | `estado` (`en_fila`, `corriendo`, `terminada` o `error`), `avance {hechas, total}`, `lugar_en_fila`, `resultado` |
| Página para compartir | `/dashboard/{id}` y `/dashboard/simulacion?largo_m=&ancho_m=&cosechadoras=&carros=` | HTML que funciona solo; mientras corre la recomendación, muestra el avance |

Más referencias:
- **Contrato completo:** `docs/especificacion_terreno.md` §16 y `docs/especificacion_segunda_entrega.md` §14.
- **Ejemplos de uso:** `tests/test_servidor.py`.
- **Qué significan los resultados:** `docs/resultados_finanzas.md`.

**Cuánto tarda cada cosa:**

| Qué | Tiempo |
|---|---|
| Escenario A | < 1 s |
| G real | ~40 s |
| Campo de 100 ha | ~3 min |
| Recomendación de 100 ha | ~6 min |
| Recomendación de 200 ha | ~30 min |

El bot tiene que avisar que está trabajando y no quedarse callado.

## 3. Lo que todavía no existe: el control en tiempo real

Hoy una simulación se calcula completa antes de devolver nada. El bot puede lanzar, esperar y reportar, pero **no puede intervenir a mitad de la corrida**: pausar, cambiar la estrategia o meter una falla.

Para eso hay que agregar al servidor sesiones en tiempo real por WebSocket. El plan está en `docs/planes/plan_tiempo_real.md`. Hasta que exista, el bot se construye sobre las rutas de la sección 2. Cuando exista, el bot suma los comandos en vivo sin rehacer lo anterior.

## 4. Estructura del bot

```
bot/
├── README.md              cómo correrlo y qué comandos tiene
├── requirements.txt       dependencias del bot (fijadas), aparte de las del simulador
├── .env.ejemplo           TELEGRAM_TOKEN=, HARVEST_URL=http://127.0.0.1:8000, CHATS_PERMITIDOS=
├── harvest_bot/
│   ├── cliente.py         la única parte que habla con el servidor (httpx): una función por ruta
│   ├── textos.py          cómo se ve cada respuesta (pesos, horas, avance); sin red
│   ├── comandos.py        los manejadores de Telegram; llaman a cliente.py y a textos.py
│   └── principal.py       arranque, lectura de .env y lista de chats permitidos
└── tests/                 pruebas sin red y sin Telegram
```

- **Dependencias aparte:** el CI del simulador no debe instalar la librería de Telegram. Si el bot tiene su propio paso de CI, va en un job separado.
- **`cliente.py` es la frontera:** si cambia una ruta, se cambia solo ahí.
- **`textos.py` tiene funciones puras** (dato → texto). Así se prueba que el formato es correcto sin Telegram.
- **Librería:** cualquiera asíncrona y mantenida, con la versión fijada en `bot/requirements.txt` (por ejemplo, `python-telegram-bot` o `aiogram`). La elección se anota en `docs/decisiones.md`.

## 5. Fases

### Fase 1: comandos (primero)

| Comando | Qué hace | Ruta |
|---|---|---|
| `/estado` | Si el servidor responde y con qué versión | `/api/salud` |
| `/escenarios` | Lista de escenarios y estrategias, con botones | `/api/escenarios` |
| `/correr escenario_g_real anticipada_plus 3` | Corre y responde el resumen (horas, toneladas, ocio, diésel) | `/api/escenarios/{nombre}/trace` |
| `/campo 1000 1000 2 2` | Simula el campo (largo, ancho, cosechadoras, carros) y responde los pesos con la liga al dashboard | `/api/simulaciones` y `/api/economia` |
| `/recomendar 1000 1000 1` | Pide la recomendación (el tercer número es el plazo en días, opcional), muestra el avance editando un mismo mensaje y avisa al terminar | `/api/recomendaciones` |
| `/ayuda` | Los comandos con un ejemplo de cada uno | — |

- **Antes de mandar un campo:** validar con `/api/campos/limites` y responder con el mismo mensaje que daría el servidor («el lado más corto debe medir al menos 60 m»).
- **El resumen de una corrida sale de `trace["metricas"]`.** No se recalcula nada.
- **Para el trace completo, se manda la liga, no el archivo:** el de G real pesa ~2.5 MB y el de 200 ha decenas de MB.

### Fase 2 (opcional): lenguaje natural

Un modelo de lenguaje traduce lo que escribe el usuario («¿cuántas máquinas necesito para 100 hectáreas si solo tengo un día?») a las mismas funciones de `cliente.py`, usadas como herramientas.

- **El modelo no contesta números de memoria:** cada número de la respuesta viene del resultado de una herramienta. Si no hay resultado, dice que no lo sabe.
- **Herramientas cerradas:** solo las funciones de `cliente.py`, con sus parámetros validados. Nada de ejecutar código ni de armar URL libres.
- **Pruebas:** que una pregunta dé la llamada esperada (por ejemplo, `recomendar(1000, 1000, plazo_dias=1)`), con un modelo falso.

### Fase 3: tiempo real

Cuando el servidor tenga sesiones (`docs/planes/plan_tiempo_real.md`), el bot suma:
- `/en_vivo escenario_g_real` para abrir una sesión;
- botones para pausar, reanudar y cambiar la velocidad;
- `/estrategia anticipada_plus`, `/averia carro_1 10` (10 min de campo) y `/obstaculo` para intervenir en la corrida (las averías y los obstáculos son los de `docs/planes/plan_eventos_nivel1.md`, metidos en vivo);
- un mensaje que se va editando con el tick, el reloj, las toneladas y el ocio. Nada de un mensaje por tick.

## 6. Detalles que hay que manejar

- **Una recomendación a la vez:** si hay otra corriendo, la nueva queda `en_fila`. El bot debe decir «estás en el lugar N de la fila».
- **El servidor guarda todo en memoria:** si se reinicia, se pierden las recomendaciones en curso. Un 404 en `/api/recomendaciones/{id}` se explica así al usuario, sin mostrar el error técnico.
- **Errores:** llegan en `detail`, con `mensaje` y `errores`. Se muestran tal cual, sin el código HTTP.
- **Consultas del avance:** una cada 2–5 s basta.
- **Límites de Telegram:**
  - el avance se muestra **editando un mensaje**, no mandando uno nuevo por cada consulta;
  - Telegram limita cuántos mensajes y ediciones se mandan por segundo, así que conviene no editar si el texto no cambió.
- **Unidades del dueño:** pesos con separador de miles, horas con un decimal, hectáreas y toneladas. Las claves internas (`tiempo_ocioso_total`) se traducen a palabras.

## 7. Seguridad

- **Token:**
  - va en `bot/.env`, que nunca se sube (`.env` ya está en `.gitignore`);
  - se sube solo `bot/.env.ejemplo`, sin valores;
  - si el token se filtra, se revoca con BotFather.
- **Quién lo usa:** el bot responde solo a los `chat_id` de `CHATS_PERMITIDOS`. Sin esa lista, cualquiera que encuentre el bot podría lanzar corridas de 30 minutos y saturar la máquina.
- **No exponer el servidor:** con *long polling*, el bot le pregunta a Telegram por los mensajes nuevos. Así funciona en la misma máquina que el servidor, y el servidor sigue escuchando solo en `127.0.0.1`. Un webhook o un túnel público es otra decisión (la mejora M6), con sus propios riesgos.
- **Los datos de los usuarios no salen de Telegram:** el bot no guarda conversaciones. Si guarda algo (por ejemplo, el id de la última recomendación por chat), va en memoria o en un archivo local que no se sube.

## 8. Pruebas

- **Sin red y sin Telegram:**
  - `cliente.py` se prueba contra la app real con `fastapi.testclient.TestClient(crear_app(simulador=..., recomendador=...))`, igual que `tests/test_servidor.py` (simulador y recomendador falsos);
  - `textos.py`, con datos fijos.
- **Los manejadores** se prueban con objetos falsos de mensaje: el texto que devuelven y los botones que ponen.
- **Una prueba de punta a punta** con el servidor real es opcional y se omite si el servidor no está encendido, como `LiveServerSimulatesAFieldAndRecommendsAFleet` en Unity.

## 9. Forma de trabajo del equipo

- **Ramas y PR:** una rama propia y un PR por fase o paso, con el merge solo con el CI en verde. Nunca un push directo a `development` ni a `main`.
- **Regresiones:** `tests/test_regresion.py` (A–F, sin cambiar ni un byte) y `tests/test_regresion_g.py` (G) tienen que seguir pasando. El bot no debería tocarlas; si las toca, algo se metió donde no va.
- **Decisiones:** cada decisión (librería, comandos, formato de los mensajes) va a `docs/decisiones.md`, con su alternativa y su porqué.
- **Por dónde empezar a leer:**
  1. `docs/estado_y_pendientes.md`;
  2. `src/harvest_sim/servidor.py` y `tests/test_servidor.py`;
  3. el plan de tiempo real, antes de la fase 3.

## 10. Integración con el dashboard web (2 dic 2026)

El dashboard (`web/`, publicado en Firebase: https://harvest-db977.web.app) tiene una página **Telegram** que muestra en vivo lo que hace el bot. Para aparecer ahí, el bot registra cada comando que atiende:

```http
POST /api/actividad
X-Harvest-Token: <HARVEST_BOT_TOKEN>        # solo si el servidor define esa variable
Content-Type: application/json

{"tipo": "bot_comando", "origen": "bot", "mensaje": "/correr escenario_g_real anticipada_plus",
 "datos": {"comando": "/correr", "escenario": "escenario_g_real"}, "enlace": "/corridas/escenario_g_real__anticipada_plus__s0"}
```

- `tipo`: `corrida`, `sesion`, `recomendacion`, `bot_comando`, `publicacion` o `aviso`. `origen`: `bot`.
- **No mandes el chat_id ni el nombre del usuario** en `datos`: la actividad es pública en el dashboard.
- Con `HARVEST_FIRESTORE=1` el servidor la copia a Firestore (colección `actividad`); sin eso queda en memoria (`GET /api/actividad`).
- **Enlaces profundos** que el bot puede mandar al usuario: `https://harvest-db977.web.app/corridas/<id>` (id = `<escenario>__<estrategia>__s<seed>`), `/en-vivo/<sesion>` (una sesión abierta con `POST /api/sesiones`), `/experimentos/<nombre>`.
- Para que una corrida del bot quede en el dashboard: `POST /api/publicar` con el mismo cuerpo que `/api/simulaciones` (devuelve `{"id"}`); para una sesión en vivo terminada, `POST /api/sesiones/{id}/publicar`.
- La fase 3 (tiempo real) ya tiene servidor: `POST /api/sesiones`, `WS /ws/sesiones/{id}` y `POST /api/sesiones/{id}/comandos` con `origen: "bot"` (ver `docs/planes/plan_tiempo_real.md` y `src/harvest_sim/sesiones.py`).
