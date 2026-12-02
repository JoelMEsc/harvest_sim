# Pendientes: reproducción automática en Unity al correr desde el bot de Telegram

> **Estado:** propuesta y lista de pendientes para revisión (Joel / Giovanni). **Aún no implementado.**
>
> **Contexto:** el bot de Telegram (`bot/`) ya ejecuta simulaciones contra el servidor FastAPI (`src/harvest_sim/servidor.py`), y el cliente 3D en Unity (`harvest-simu-visualization`, `TraceClient.cs`) consume ese mismo servidor. Sin embargo, ambos clientes operan de forma independiente: cuando el bot corre una simulación, Unity no se entera ni la reproduce automáticamente.

---

## 1. Diagnóstico: por qué hoy no funciona en automático

1. **El servidor es únicamente *request–response* (`src/harvest_sim/servidor.py`):**
   - Cuando el bot ejecuta `/correr` (`GET /api/escenarios/{nombre}/trace`) o `/campo` (`POST /api/simulaciones`), `servidor.py` calcula el `trace` (o lo toma de `cache: OrderedDict`), se lo devuelve solo a la petición HTTP del bot y **no registra ni anuncia cuál fue la última corrida ejecutada**.
2. **Unity solo descarga traces por acción manual (`TraceClient.cs`):**
   - `TraceClient` únicamente llama a `GetTrace(...)` o `SimulateFieldRoutine(...)` cuando el usuario pulsa un botón del HUD (`Simulate()` o `SimulateField()`).
   - No existe ningún mecanismo de escucha (*polling*, SSE o WebSocket) para detectar corridas disparadas desde otro cliente.
   - Si el usuario pulsa «Simular» en Unity después de usar el bot, Unity envía su propia petición con lo que esté seleccionado en sus dropdowns, ignorando o sobreescribiendo visualmente lo que pidió el bot.

---

## 2. ¿Se puede lograr que Unity corra automáticamente? Alternativas

**Sí.** Existen tres enfoques posibles según la prioridad (demo inmediata vs. plan de tiempo real M4 en [`docs/planes/plan_tiempo_real.md`](planes/plan_tiempo_real.md)):

| Opción | Cómo funciona | Ventajas | Desventajas / alcance |
|---|---|---|---|
| **A. Puente HTTP ligero (*polling* de última corrida)** *(recomendada a corto plazo)* | El servidor guarda metadatos de la última corrida (`run_id`, `origen`, `estado`, parámetros y referencia al `trace` en caché) y expone `GET /api/ultima_corrida` + `GET /api/corridas/{run_id}/trace`. `TraceClient` consulta metadatos cada 1–2 s (igual que ya hace `RecommendRoutine`) y, al ver un `run_id` nuevo de `origen=bot`, descarga el JSON ya calculado y llama a `controller.LoadTraceJson(...)`. | Sin dependencias nuevas en Python ni en Unity; reutiliza la caché (no simula dos veces); cambios pequeños en `servidor.py` y `TraceClient.cs`; funciona ya con Fase 1 del bot. | Latencia de 1–2 s en detectar la corrida; reproduce el trace completo al terminar (no tick a tick en vivo). |
| **B. Canal push (WebSocket / SSE solo de notificaciones)** | El servidor avisa por WebSocket o Server-Sent Events cada vez que termina una corrida del bot; Unity descarga el trace al instante. | Sin *polling* periódico; reacción inmediata. | Requiere `websockets` en Python y `ClientWebSocket` (con puente al hilo principal de Unity) en C#, casi el mismo esfuerzo base que M4 pero sin control en vivo. |
| **C. Sesiones en tiempo real (M4, `plan_tiempo_real.md`)** | El bot abre una sesión viva (`POST /api/sesiones`) y Unity se conecta a `/ws/sesiones/{id}` como segundo observador, recibiendo ticks en vivo y comandos (`/pausar`, `/estrategia`, `/averia`). | Solución definitiva: auto-reproducción + intervención en vivo desde Telegram y Unity sincronizados. | Depende de completar T0–T6 de `docs/planes/plan_tiempo_real.md`. |

> **Nota:** la **Opción A** no estorba ni contradice a **M4 (Opción C)**; sirve como puente rápido para demostrar `/correr` y `/campo` de Fase 1 conectados en automático con Unity mientras avanza M4.

---

## 3. Decisiones por acordar antes de implementar

Registrar lo acordado en [`docs/decisiones.md`](decisiones.md):

- [ ] **Elegir el enfoque:** ¿hacemos la **Opción A** (puente HTTP rápido) ahora, o esperamos a resolverlo directamente con **M4** (Opción C)?
- [ ] **Qué comandos del bot disparan reproducción en Unity:**
  - `/correr` y los botones de `/escenarios` (sí).
  - `/campo` (sí, cargando además el enlace de dashboard).
  - `/recomendar`: decidir si al terminar debe cargar automáticamente la flota recomendada en Unity o solo mostrarla en Telegram.
- [ ] **Política cuando Unity ya está ocupado o reproduciendo:**
  - Si el usuario está viendo una simulación y llega un `/correr` del bot: ¿reemplaza de inmediato o espera / muestra aviso?
  - Si Unity está en medio de su propia petición (`busy == true`): diferir la carga remota hasta que termine.
- [ ] **Corridas anteriores al abrir Unity:** al iniciar Unity (`Start()`), tomar el `run_id` actual como punto de partida para **no** disparar automáticamente una corrida vieja hecha antes de abrir el cliente.
- [ ] **Reinicio del servidor:** incluir un identificador de arranque (`server_id` o timestamp de inicio) junto con `run_id` para que Unity detecte si `servidor.sh` se reinició y el contador volvió a 1.

---

## 4. Pendientes en `harvest_sim` (servidor FastAPI y `bot/`)

### 4.1 Servidor (`src/harvest_sim/servidor.py`)
- [ ] **Registrar la última corrida en memoria (protegido con `threading.Lock`):**
  - Guardar un diccionario de estado ligero con: `run_id` (incremental, ej. `c1`, `c2`…), `server_id` (UUID por instancia del servidor), `estado` (`"corriendo"`, `"lista"`, `"error"`), `origen` (`"bot"`, `"unity"`, `"api"`), `tipo` (`"escenario"` o `"campo"`), parámetros (`escenario`, `estrategia`, `seed`, `campo`, `cosechadoras`, `carros`), `etiqueta` sugerida para Unity y la clave/referencia al `trace` en `cache`.
  - Marcar `estado = "corriendo"` al inicio de `correr(...)` y `estado = "lista"` al validar el trace (o `"error"` si falla), para que Unity pueda mostrar en el HUD que el bot lanzó una corrida en curso.
  - Conservar un historial acotado (ej. últimas N corridas, alineado con `TAMANO_CACHE = 64`) para no filtrar memoria.
- [ ] **Identificar el origen de la petición (compatible hacia atrás):**
  - Aceptar header opcional `X-Origen` (o parámetro opcional `origen`, valor por defecto `"api"`) en `GET /api/escenarios/{nombre}/trace` y `POST /api/simulaciones`.
  - Permitir ese header en `CORSMiddleware` (ya tiene `allow_headers=["*"]`).
  - Así Unity nunca se auto-dispara con corridas cuyo `origen == "unity"`.
- [ ] **Exponer endpoints de consulta para sincronización:**
  - `GET /api/ultima_corrida` → devuelve solo los metadatos ligeros (< 1 KB, **sin** el cuerpo del trace) o `{"run_id": null}` si no ha corrido nada aún.
  - `GET /api/corridas/{run_id}/trace` → devuelve el JSON del trace ya calculado/en caché **sin volver a ejecutar el simulador** (`404` si no existe/expiró, `202` o `409` si sigue `"corriendo"`).
- [ ] **Pruebas (`tests/test_servidor.py`):**
  - Verificar que una corrida con `X-Origen: bot` actualiza `GET /api/ultima_corrida` y que `GET /api/corridas/{run_id}/trace` devuelve el mismo trace **sin llamar al simulador por segunda vez**.
  - Verificar que las peticiones sin `X-Origen` siguen funcionando igual que antes.
  - Confirmar que `tests/test_regresion.py` y `tests/test_regresion_g.py` no se ven afectadas.

### 4.2 Bot de Telegram (`bot/harvest_bot/`)
- [ ] **Enviar `X-Origen: bot` en `bot/harvest_bot/cliente.py`:**
  - Configurar el header por defecto en el `httpx.AsyncClient` (o en `correr_escenario` y `simular_campo`).
- [ ] **Opcional — confirmación en `textos.py`:**
  - Indicar brevemente en el resumen de `/correr` y `/campo` que la corrida quedó disponible para reproducirse en Unity (sin asumir que Unity esté abierto).
- [ ] **Pruebas (`bot/tests/`):**
  - Comprobar que `ClienteHarvest` envía el header `X-Origen: bot`.

---

## 5. Pendientes en Unity (`harvest-simu-visualization`, `TraceClient.cs`)

Referencia basada en el `TraceClient.cs` actual:

- [ ] **Enviar `X-Origen: unity` en todas las peticiones propias:**
  - En `TraceClient.Request(...)`, agregar `request.SetRequestHeader("X-Origen", "unity");` para que el servidor distinga corridas iniciadas desde el HUD de Unity vs. las del bot.
- [ ] **Agregar estado y corrutina de escucha (*auto-sync*) en `TraceClient.cs`:**
  - Bandera configurable en el Inspector (y/o toggle en el HUD): `public bool autoLoadRemoteRuns = true;` y `public float remotePollSeconds = 1.5f;`.
  - Al terminar `RefreshScenariosRoutine()` con `serverHealthy == true`:
    1. Consultar `GET /api/ultima_corrida` una vez para guardar `lastSeenRunId` y `lastServerId` (evita cargar corridas viejas al abrir Unity).
    2. Arrancar la corrutina de escucha periódica (`WaitForSecondsRealtime(remotePollSeconds)`), similar a `RecommendRoutine`.
  - Detener la corrutina en `OnDisable()` / `OnDestroy()` y evitar instancias duplicadas si el usuario pulsa `RefreshScenarios()`.
- [ ] **Descargar y reproducir automáticamente al detectar un `run_id` nuevo:**
  - Ignorar si `origen == "unity"`, si `run_id == null` o si coincide con `(lastServerId, lastSeenRunId)`.
  - Si `estado == "corriendo"`: actualizar el HUD (`controller.hud.SetServerState(ServerState.Simulating, "Telegram está simulando…")`) sin bloquear indefinidamente si falla.
  - Si `estado == "lista"` (y `!busy`):
    1. Marcar `SetBusy(true)`.
    2. Descargar `GET /api/corridas/{run_id}/trace` (con timeout adecuado para traces grandes de 100–200 ha).
    3. Llamar a `controller.LoadTraceJson(body, label)` y asegurar que `PlaybackController` inicie/reinicie la reproducción desde el tick 0 sin requerir clic en «Play» o «Simular».
    4. Actualizar `lastSeenRunId` y `lastServerId`.
    5. Si la corrida es de tipo `campo`, actualizar `dashboardUrl` para que `OpenDashboard()` abra la corrida enviada por el bot.
    6. Restaurar `SetBusy(false)` y mostrar en el HUD que la corrida llegó desde Telegram (con escenario/campo, estrategia y seed).
- [ ] **Sincronizar controles del HUD sin disparar loops:**
  - Al recibir una corrida remota, reflejar en los dropdowns/inputs (`scenarioDropdown`, `strategyDropdown`, `seedInput` o `FieldPanel`) los parámetros recibidos usando `SetValueWithoutNotify(...)` para no disparar `SyncStrategies()` ni re-lanzar peticiones por accidente.
- [ ] **Detalles y casos borde revisados en `TraceClient.cs`:**
  - **Versión de esquema en `CheckHealth()`:** actualmente verifica `(string)health["schema_version"] is "2.2" or "2.3" or "2.4"`. Confirmar que acepte `"2.5"` (G realista) y, a futuro, `"2.6"` (eventos / comandos de M4) si el servidor llega a reportarlas en `/api/salud`.
  - **Concurrencia con `Simulate()` / `SimulateField()`:** si Unity está `busy` descargando su propia simulación cuando llega una del bot, no lanzar dos descargas simultáneas; revisar de nuevo en el siguiente ciclo del *poll* al liberarse `busy`.
  - **Errores transitorios de red:** si un poll aislado a `/api/ultima_corrida` falla, no sobreescribir el trace actual con `LoadLocalAfterError(...)` de golpe; contar fallos consecutivos o solo marcar `ServerState.Offline` sin borrar la simulación que el usuario está viendo.
- [ ] **Pruebas en Unity:**
  - **EditMode:** parseo de JSON de `/api/ultima_corrida` (sin corridas, `corriendo`, `lista` de escenario, `lista` de campo, `error`, `origen: "bot"` vs `"unity"`).
  - **PlayMode:** con el servidor levantado (o mock), disparar una petición con `X-Origen: bot` y comprobar que `TraceClient` carga y reproduce el trace automáticamente sin pulsar `simulateButton`, y que pulsar `Simulate()` desde Unity no provoca una doble carga.

---

## 6. Relación con M4 (tiempo real por WebSocket)

Si posteriormente se implementa [`docs/planes/plan_tiempo_real.md`](planes/plan_tiempo_real.md):
- En lugar de consultar `/api/ultima_corrida`, Unity podrá consultar `GET /api/sesiones` (o un canal WebSocket de avisos) para detectar automáticamente sesiones abiertas por `/en_vivo` desde el bot y conectarse a `/ws/sesiones/{id}` como observador en vivo.
- El diseño de los pendientes de las secciones 4 y 5 (distinguir `origen`, no auto-disparar loops en el HUD, toggle `autoLoadRemoteRuns` y arranque automático en `PlaybackController`) se reutiliza directamente en la etapa T6 de Unity en vivo.
