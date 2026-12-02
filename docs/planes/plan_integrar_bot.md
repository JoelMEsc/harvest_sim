# Plan: integrar el bot de Telegram (`branch-ilan`) a `development`

> Estado: **hecho** (2 dic 2026): las correcciones 2.1–2.6 están aplicadas; falta la prueba manual con un bot real (§3, paso 3). Propuesto el mismo día. Rama de origen: `origin/branch-ilan`, commit `7e97bfc` («Agregado bot deterministico de Telegram para comandos»). Guía que implementa: `docs/guia_bot_telegram.md`, fase 1.

## 1. Qué trae la rama

- Una carpeta `bot/` con su propio paquete y sus pruebas:
  - paquete `harvest_bot`: `cliente.py`, `comandos.py`, `textos.py` y `principal.py`;
  - 17 pruebas, que no usan red ni Telegram. Pasan con `PYTHONPATH=bot:src pytest -q bot/tests`.
- Comandos `/estado`, `/ayuda`, `/escenarios` (con botones), `/correr`, `/campo` y `/recomendar`. Todos usan la API REST actual y no cambian el servidor ni la simulación.
- Documentación:
  - el tutorial `docs/tutorial_bot_telegram.md`;
  - `bot/README.md` y `bot/.env.example`;
  - una entrada en `docs/decisiones.md`.
- Un job `bot-test` en `.github/workflows/ci.yml`.

El cliente HTTP coincide con el servidor actual: rutas, campos y formato de error (`detail.mensaje` y `detail.errores`). El diseño sigue la guía, con REST primero y WebSocket después (`plan_tiempo_real.md`).

## 2. Correcciones antes de integrar

Cada corrección se verifica sola. El orden importa: la 2.1 va primero, porque las demás se prueban sobre `development` al día.

### 2.1 Conflicto en `docs/decisiones.md`

- **Problema:** la rama sale de `24e4e71`, anterior a #69. Las dos ramas agregan una entrada al final de `docs/decisiones.md`, así que `git merge-tree` marca conflicto en ese archivo. Los demás archivos se mezclan sin conflicto.
- **Corrección:** traer `development` a la rama (merge o rebase) y conservar las dos entradas en orden de fecha: primero «RF: resultados regenerados después de #64» y después «Bot de Telegram (Fase 1)». Las dos son del 2 de diciembre.
- **Verificación:** `git merge-tree --write-tree origin/development <rama>` no reporta conflictos, y las dos entradas aparecen completas, una sola vez cada una.

### 2.2 El bot no debe ser dependencia de la simulación

- **Problema:** `pyproject.toml` agrega `dependencies = ["python-telegram-bot==21.10"]`. Con eso, cualquier `pip install -e .`, incluido el job principal del CI y quien solo quiera simular, instala el bot. Contradice la decisión de la misma rama («`bot/requirements.txt` separado del simulador»).
- **Corrección:** quitar el bloque `dependencies` de `pyproject.toml`. Las dependencias del bot viven solo en `bot/requirements.txt`, que ya las trae: `python-telegram-bot`, `httpx`, `python-dotenv` y `pytest`.
- **Verificación:**
  - en un venv limpio, `pip install -r requirements.txt && pip install -e .` no instala `telegram`: `python -c "import telegram"` falla;
  - el job `bot-test` sigue pasando, porque instala `bot/requirements.txt` antes.

### 2.3 `dotenv==0.9.9` sobra en `requirements.txt`

- **Problema:** `requirements.txt` es el archivo de la simulación, y ahora trae `dotenv==0.9.9`. Ese paquete no es el que usa el bot: el bot importa `from dotenv import load_dotenv`, que viene de `python-dotenv`, y `python-dotenv` ya está en `bot/requirements.txt`. Nada en `src/`, `tools/` ni `viz/` importa `dotenv`.
- **Corrección:** quitar la línea de `requirements.txt`.
- **Verificación:**
  - `grep -rn "dotenv" src tools viz` no devuelve nada;
  - la suite completa pasa sin `dotenv` instalado;
  - el bot arranca con solo `bot/requirements.txt`.

### 2.4 `uv.lock` no corresponde al proyecto

- **Problema:** el proyecto se instala con `pip` y `requirements.txt` (README, CI, `scripts/verificar_instalacion.sh`). `uv.lock` solo describe las dependencias del bot que agregó `pyproject.toml` (anyio, certifi, h11, httpx, …), no las de la simulación. Al quitar la 2.2, queda desactualizado.
- **Corrección:** quitar `uv.lock`. Si el equipo decide usar uv, eso se discute aparte y va a `decisiones.md`, con un lock completo.
- **Verificación:** `git ls-files | grep uv.lock` no devuelve nada, y el CI pasa.

### 2.5 Las ligas al dashboard no abren desde el celular

- **Problema:** el bot arma las ligas con `HARVEST_URL` (`http://127.0.0.1:8000/dashboard/...`). Esa dirección solo existe en la computadora donde corre el servidor, así que desde Telegram en el celular la liga no abre. El tutorial dice, con razón, que el servidor escucha solo en `127.0.0.1`.
- **Corrección recomendada:** que el bot mande el dashboard como **archivo HTML adjunto** (`send_document`) en lugar de una liga:
  - El bot pide la página a `/dashboard/simulacion?...` o `/dashboard/{id}` y la reenvía.
  - Las páginas son autocontenidas: las gráficas van en base64 (`viz/dashboard.py:63`, `viz/dashboard_finanzas.py:70`), así que el archivo se abre sin el servidor.
  - En una recomendación, el adjunto se manda solo cuando el estado es `terminada`. Antes, `/dashboard/{id}` responde 202 con una página de espera.
- **Alternativa:** una variable opcional `HARVEST_URL_PUBLICA` para las ligas, igual a `HARVEST_URL` por defecto, y documentar que solo sirve si el servidor se expone a propósito, por ejemplo con un túnel. Es más simple, pero obliga a exponer el servidor.
- **Verificación:**
  - prueba sin red: el manejador de `/campo` llama a `send_document` con un HTML que empieza con `<!DOCTYPE html>` y contiene `data:image/png;base64`;
  - en `/recomendar`, no se adjunta nada mientras el estado sea `en_fila` o `corriendo`.

### 2.6 `/campo` descarga el trace sin usarlo

- **Problema:** `/campo` llama primero a `simular_campo` (`POST /api/simulaciones`, que devuelve el trace completo) y después a `economia_campo` (`POST /api/economia`). El resumen solo usa la respuesta de economía (`texto_resumen_campo(largo_m, ancho_m, eco, …)`). La caché del servidor evita simular dos veces, pero el trace entero viaja al bot y se tira.
- **Corrección:** quitar la llamada a `simular_campo` en `comandos.campo`, porque `/api/economia` ya simula el campo si no está en caché. `simular_campo` puede quedarse en el cliente para uso futuro, por ejemplo para mandar el trace a Unity.
- **Verificación:**
  - en `test_comandos.py`, el doble del cliente registra que `/campo` solo llamó a `limites_campo` y `economia_campo`;
  - el resumen en pesos sale igual que antes con el mismo campo y la misma seed.

## 3. Cómo integrarlo

1. Aplicar 2.1 a 2.6 en una rama de tema sobre `development` actualizado. Commits en español, uno por corrección.
2. Correr:
   - la suite completa: `SDL_VIDEODRIVER=dummy MPLBACKEND=Agg .venv/bin/python -m pytest -q -p no:cacheprovider`;
   - las pruebas del bot: `PYTHONPATH=bot:src pytest -q bot/tests`.
3. Prueba manual con un bot real, con el servidor y el bot en la misma máquina:
   - `/estado`;
   - `/escenarios`, elegir G real y correrlo;
   - `/campo 300 200 2 2`: llega el resumen en pesos y el dashboard adjunto;
   - `/recomendar 300 200 1`: el avance se edita en un solo mensaje, y el resultado llega con el dashboard adjunto;
   - un chat fuera de `CHATS_PERMITIDOS` recibe el aviso de no autorizado.
4. PR a `development` con los dos jobs del CI en verde.
5. Actualizar `docs/estado_y_pendientes.md` §4.1b (bot de Telegram): fase 1 hecha. Después siguen la fase 2 (lenguaje natural) y el control en vivo, que depende de `plan_tiempo_real.md`.

## 4. Riesgos

- **Archivos grandes:** Telegram acepta documentos de hasta 50 MB enviados por bots. Los dashboards pesan unos 50 KB (medidos: 46 KB uno de 6 ha y 52 KB una recomendación de 200 ha), así que caben de sobra. Si un dashboard creciera mucho, se manda comprimido.
- **Hallazgo de la revisión de código (R3-P7-1):** en campos con lado corto, menos de unos 96 m de largo, el patio tiene menos de 8 bases, y `/campo` con flotas grandes o `/recomendar` pueden responder «el mapa tiene N bases y hay M agentes». El bot ya muestra ese error al usuario. La corrección va en el servidor, no en el bot.
- **Saturación del servidor:** la lista blanca `CHATS_PERMITIDOS` y la fila de un solo trabajador limitan la carga. Las recomendaciones de 200 ha tardan unos 85 min.
