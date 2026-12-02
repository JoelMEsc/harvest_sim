# Bot de Telegram de `harvest_sim`

Bot de Telegram (Fase 1 de [`docs/guia_bot_telegram.md`](../docs/guia_bot_telegram.md)) para consultar y controlar simulaciones de `harvest_sim` a través de la API REST del servidor FastAPI.

El bot **no calcula ni decide nada**: únicamente llama al servidor Python y muestra sus resultados en lenguaje legible.

---

## Instalación (entorno separado del simulador)

Las dependencias del bot van aparte de las del simulador:

```bash
cd bot
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Configuración

1. Crea tu bot en Telegram con [@BotFather](https://t.me/BotFather) (`/newbot`) y copia el token.
2. Obtén tu `chat_id` (por ejemplo con [@userinfobot](https://t.me/userinfobot)).
3. Copia la plantilla y llena tus datos:

```bash
cp .env.ejemplo .env
```

Edita `bot/.env` (nunca se sube a git):

```env
TELEGRAM_TOKEN=tu_token_de_botfather
HARVEST_URL=http://127.0.0.1:8000
CHATS_PERMITIDOS=123456789
```

## Cómo correrlo

1. En una terminal, levanta el servidor de `harvest_sim` desde la raíz del repositorio:

```bash
bash scripts/servidor.sh
```

2. En otra terminal, arranca el bot (usa *long polling*, así que el servidor sigue escuchando solo en `127.0.0.1`):

```bash
cd bot
source .venv/bin/activate
python -m harvest_bot
```

## Comandos disponibles

| Comando | Qué hace | Ejemplo |
|---|---|---|
| `/estado` | Comprueba si el servidor responde, su versión y modo de simulador | `/estado` |
| `/ayuda` | Muestra todos los comandos con ejemplos | `/ayuda` |
| `/escenarios` | Lista escenarios y estrategias agrupados, con botones para correrlos | `/escenarios` |
| `/correr <escenario> [estrategia] [seed]` | Ejecuta un escenario y devuelve el resumen de métricas y liga al trace | `/correr escenario_g_real anticipada_plus 3` |
| `/campo <largo_m> <ancho_m> <cosechadoras> <carros> [seed] [modo]` | Valida límites, simula el campo, reporta costos en MXN y adjunta el dashboard (HTML que abre sin el servidor) | `/campo 1000 1000 2 2` |
| `/recomendar <largo_m> <ancho_m> [plazo_dias]` | Lanza recomendación de flota en segundo plano, edita un único mensaje con el avance y, al terminar, adjunta el dashboard | `/recomendar 1000 1000 1` |

## Pruebas (sin red y sin Telegram)

Con el entorno virtual del bot activo (y `harvest_sim` accesible en `PYTHONPATH=../src` para las pruebas de integración contra `crear_app`):

```bash
cd bot
PYTHONPATH=.:../src pytest -q tests
```
