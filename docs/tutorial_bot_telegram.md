# Tutorial: crear tu bot en Telegram con BotFather y enlazarlo a `harvest_sim`

> Paso a paso para crear un bot de pruebas en Telegram con `@BotFather`, configurarlo en `bot/.env` y probarlo en local contra el servidor de `harvest_sim`.
>
> Para la arquitectura, fases y reglas de diseño del módulo, consulta [`docs/guia_bot_telegram.md`](guia_bot_telegram.md). Para el control en tiempo real por WebSocket (Fase 3), revisa [`docs/planes/plan_tiempo_real.md`](planes/plan_tiempo_real.md).

---

## Cómo se conecta todo en local

```
Telegram (tu celular / escritorio)
        │  long polling (el bot consulta a Telegram)
        ▼
bot/ (python -m harvest_bot)   ◄── lee bot/.env (TELEGRAM_TOKEN, CHATS_PERMITIDOS)
        │  HTTP local (http://127.0.0.1:8000)
        ▼
Servidor FastAPI (scripts/servidor.sh)
        │
        ▼
Simulación Python (harvest_sim)  ◄── única fuente de verdad
```

- **No necesitas abrir puertos ni túneles:** el bot usa *long polling*, así que corre en tu misma máquina y el servidor sigue escuchando únicamente en `127.0.0.1`.
- **Un bot por persona para pruebas:** Telegram no permite dos instancias haciendo *long polling* con el mismo token a la vez. Crear tu propio bot en BotFather toma ~2 minutos y evita conflictos con el resto del equipo.

---

## Requisitos previos

1. Una cuenta de Telegram (app móvil, escritorio o [Telegram Web](https://web.telegram.org)).
2. El repositorio `harvest_sim` clonado y su entorno virtual base instalado con Python 3.12 (ver `README.md`, sección *Cómo probarlo*).

---

## Paso 1: Crear el bot con `@BotFather`

1. En Telegram, busca **`@BotFather`** (o abre [https://t.me/BotFather](https://t.me/BotFather)).
   > Verifica que tenga la **insignia azul de cuenta verificada** para asegurarte de hablar con el bot oficial de Telegram.
2. Inicia el chat con **`/start`** (o el botón **Iniciar**).
3. Envía el comando:
   ```text
   /newbot
   ```
4. **Elige el nombre visible del bot** (puede llevar espacios y mayúsculas, y lo puedes cambiar después). Por ejemplo:
   ```text
   Harvest Sim Pruebas
   ```
5. **Elige el `username` del bot.** Debe ser único en todo Telegram y **terminar en `bot` o `_bot`** (sin espacios). Por ejemplo:
   ```text
   harvest_sim_tuusuario_bot
   ```
   Si ya está ocupado, BotFather te pedirá probar otro.
6. Al confirmar, BotFather responderá con un mensaje parecido a este:
   ```text
   Done! Congratulations on your new bot. You will find it at t.me/harvest_sim_tuusuario_bot.
   ...
   Use this token to access the HTTP API:
   1234567890:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   Keep your token secure and store it safely, it can be used by anyone to control your bot.
   ```
7. **Copia y guarda ese token** (lo usarás en el Paso 4). Nunca lo compartas en chats públicos, capturas ni commits de git.

> **¿Hace falta configurar los comandos en BotFather con `/setcommands`?**
> No es necesario: al arrancar, `harvest_bot` registra automáticamente el menú oficial de comandos en Telegram (`/estado`, `/ayuda`, `/escenarios`, `/correr`, `/campo` y `/recomendar`) mediante `set_my_commands`.
> Si quieres, en BotFather puedes personalizar más adelante la descripción (`/setdescription`), el texto «Acerca de» (`/setabouttext`) o la foto (`/setuserpic`).

---

## Paso 2: Obtener tu `chat_id`

Por seguridad, el bot **exige** `CHATS_PERMITIDOS` y solo responde a los `chat_id` listados en `bot/.env` (así nadie externo puede lanzar simulaciones largas y saturar tu computadora).

Tienes dos formas de obtener tu `chat_id`:

### Opción A: Con un bot de información (más rápida)
1. Busca **`@userinfobot`** en Telegram ([https://t.me/userinfobot](https://t.me/userinfobot)) y pulsa **Iniciar** (`/start`).
2. Copia el número que aparece junto a **`Id`** (por ejemplo `123456789`).

### Opción B: Usando el propio `harvest_bot` (sin bots de terceros)
1. En el Paso 4, pon temporalmente `CHATS_PERMITIDOS=0` en `bot/.env`.
2. Arranca el bot (Paso 5) y envíale `/start` desde tu cuenta de Telegram.
3. El bot te responderá:
   ```text
   Este chat no está autorizado para usar el bot (tu chat_id es 123456789).
   Agrega tu chat_id a CHATS_PERMITIDOS en bot/.env y reinicia el bot.
   ```
4. Reemplaza `0` por ese número en `bot/.env` y reinicia el bot (`Ctrl+C` y vuelve a ejecutarlo).

> Si quieres autorizar a más personas (o probar en más de un chat), separa los IDs con comas, por ejemplo: `CHATS_PERMITIDOS=123456789,987654321`.

---

## Paso 3: Instalar las dependencias del bot

El bot usa un entorno virtual **separado** del simulador para no mezclar dependencias con el CI de `harvest_sim`:

```bash
cd bot
python3 -m venv .venv
source .venv/bin/activate        # En Windows (PowerShell/CMD): .venv\Scripts\activate
pip install -r requirements.txt
```

Esto instala `python-telegram-bot`, `httpx`, `python-dotenv` y `pytest` con versiones fijadas.

---

## Paso 4: Enlazar tu bot al proyecto (`bot/.env`)

Dentro de la carpeta `bot/`, crea tu archivo `.env` a partir de la plantilla:

```bash
cp .env.example .env             # En Windows: copy .env.example .env
```

Abre `bot/.env` y completa las tres variables:

```env
# Token obtenido con @BotFather
TELEGRAM_TOKEN=1234567890:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Dirección local del servidor FastAPI de harvest_sim
HARVEST_URL=http://127.0.0.1:8000

# Tu chat_id (o varios separados por coma)
CHATS_PERMITIDOS=123456789
```

**Verificación de seguridad antes de seguir:** `.gitignore` ya ignora `.env` y `*.env`. Puedes comprobar con `git status` desde la raíz que `bot/.env` **no aparece** como archivo para subir.

---

## Paso 5: Levantar el servidor y arrancar el bot

Necesitas **dos terminales** abiertas al mismo tiempo:

### Terminal 1 — Servidor de `harvest_sim` (desde la raíz del repositorio)

Activa el entorno del simulador y levanta FastAPI:

```bash
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
bash scripts/servidor.sh
```

Deberías ver a `uvicorn` escuchando en `http://127.0.0.1:8000` (la documentación interactiva de la API está en `http://127.0.0.1:8000/docs`).

> **Consejo para pruebas muy rápidas:** si solo quieres verificar comandos y respuestas del bot sin esperar simulaciones reales, puedes levantar el servidor en modo ejemplo:
> ```bash
> bash scripts/servidor.sh --ejemplo
> ```
> Si cambias el puerto del servidor (`PUERTO=9000 bash scripts/servidor.sh`), actualiza también `HARVEST_URL` en `bot/.env`.

### Terminal 2 — Bot de Telegram (desde `bot/`)

Activa el entorno del bot y ejecútalo:

```bash
cd bot
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
python -m harvest_bot
```

Si todo está bien configurado, verás una línea similar en consola:

```text
2026-12-02 10:30:00 [INFO] harvest_bot.principal: Iniciando harvest_bot (servidor=http://127.0.0.1:8000, chats_autorizados=1)
```

Deja ambas terminales abiertas mientras pruebas (para detener cualquiera de las dos, presiona `Ctrl+C`).

---

## Paso 6: Probar el bot en Telegram

1. Abre el enlace `t.me/<tu_username_bot>` que te dio BotFather (o búscalo en Telegram por su `@username`).
2. Pulsa **Iniciar** (envía `/start`). El bot debe responder con el mensaje de bienvenida y la lista de comandos.
3. Sigue esta secuencia de prueba de menor a mayor tiempo de cómputo:

| Paso | Qué enviar en Telegram | Qué verifica | Tiempo aprox. |
|---|---|---|---|
| 1 | `/estado` | Conexión con el servidor FastAPI, versión de trace y modo de simulador | < 1 s |
| 2 | `/ayuda` | Menú de comandos con ejemplos | < 1 s |
| 3 | `/escenarios` | Lista agrupada y botones interactivos (prueba tocar un escenario chico como **Prueba · A** y correrlo) | < 1 s |
| 4 | `/correr escenario_a base 0` | Ejecución directa por comando y formato de resumen + liga al trace | < 1 s |
| 5 | `/correr escenario_g_real anticipada_plus 3` | Corrida del campo real de El Pueblito con aviso previo mientras calcula | ~40 s |
| 6 | `/campo 300 200 1 1` | Validación de límites, simulación de campo rectangular, costos en MXN y el dashboard como archivo HTML adjunto | pocos segundos |
| 7 | `/recomendar 300 200 1` | Recomendación en segundo plano que edita un mismo mensaje con el avance y adjunta el dashboard al terminar | ~15–60 s |

> Para probar escenarios grandes (por ejemplo `/campo 1000 1000 2 2` o `/recomendar 1000 1000 1`), considera que 100 ha tardan ~3 min en simularse y ~25 min en recomendar flota (medido el 2 dic, después de #64).

### Probar la suite automatizada (sin Telegram ni red)

Además de las pruebas manuales en Telegram, puedes correr las pruebas unitarias e integración contra el servidor en memoria desde `bot/`:

```bash
cd bot
source .venv/bin/activate
PYTHONPATH=.:../src pytest -q tests
```

---

## Solución de problemas comunes

| Problema / mensaje | Causa probable | Cómo resolverlo |
|---|---|---|
| `Error de configuración: Falta TELEGRAM_TOKEN` | No existe `bot/.env` o la variable quedó vacía | Copia `bot/.env.example` a `bot/.env` y pega el token de `@BotFather` sin comillas ni espacios extra. |
| `Error de configuración: Falta CHATS_PERMITIDOS` | `CHATS_PERMITIDOS` está vacío | Agrega tu `chat_id` numérico en `bot/.env` (ver Paso 2). |
| `Este chat no está autorizado para usar el bot (tu chat_id es ...)` | Tu `chat_id` no coincide con `CHATS_PERMITIDOS` | Copia el número que te indicó el propio mensaje, ponlo en `CHATS_PERMITIDOS` y reinicia el bot. |
| `No se pudo consultar el estado del servidor` | `scripts/servidor.sh` no está corriendo o está en otro puerto | Levanta el servidor en la Terminal 1 y verifica que `HARVEST_URL` coincida con el host y puerto. |
| `Conflict: terminated by other getUpdates request` | El mismo token está corriendo en dos terminales o en dos equipos al mismo tiempo | Cierra la otra instancia del bot o crea un bot propio en `@BotFather` para tus pruebas. |
| El bot no responde nada | Token inválido, sin conexión a internet o el proceso se detuvo | Revisa los logs en la Terminal 2; confirma que `python -m harvest_bot` sigue corriendo. |

---

## Seguridad: qué hacer si se filtra tu token

Si por accidente pegaste tu token en un lugar público o lo subiste a un commit:

1. Abre `@BotFather` en Telegram y envía `/mybots`.
2. Selecciona tu bot → **API Token** → **Revoke current token**.
3. BotFather invalidará el token anterior y te dará uno nuevo.
4. Actualiza `TELEGRAM_TOKEN` en `bot/.env` y reinicia el bot.
