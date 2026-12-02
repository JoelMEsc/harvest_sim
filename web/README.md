# harvest_sim — Dashboard Web

Interfaz web en español (México) para explorar corridas publicadas en Firestore, comparar estrategias de cosecha, revisar experimentos estadísticos, lanzar simulaciones locales y observar sesiones en vivo por WebSocket.

## Requisitos

- Node.js 20+ y npm 10+.
- (Opcional) Servidor local FastAPI corriendo desde la raíz del repo (`bash scripts/servidor.sh`) para usar las secciones **Simulador** y **En vivo**.

## Cómo ejecutarlo

```bash
cd web
npm install
npm run dev
```

Abre la URL que indique Vite (por defecto `http://localhost:5173`).

### Comandos disponibles

- `npm run dev` — servidor de desarrollo con recarga en caliente.
- `npm run build` — verificación de tipos (`tsc -b`) y compilación de producción (`vite build`).
- `npm run lint` — análisis estático con ESLint.
- `npm run preview` — previsualización local del paquete compilado en `dist/`.

## Variables de entorno

Crea `web/.env.local` (ignorado por Git) si necesitas personalizar estos valores:

| Variable | Por defecto | Descripción |
| --- | --- | --- |
| `VITE_API_URL` | `http://127.0.0.1:8000` | URL base del servidor local FastAPI (también editable desde el encabezado del dashboard). |
| `VITE_DATOS_MUESTRA` | `0` | Si es `1`, `src/lib/firestore.ts` devuelve corridas, experimento, actividad y replay de muestra sin consultar Firestore. |

Ejemplo para probar la UI sin datos publicados en Firestore:

```bash
VITE_DATOS_MUESTRA=1 npm run dev
```
