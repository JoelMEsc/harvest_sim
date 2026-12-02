"""Cliente HTTP asíncrono para la API REST de harvest_sim.

Es la única parte del bot que habla con el servidor (una función por ruta).
Si una ruta cambia en `src/harvest_sim/servidor.py`, se actualiza únicamente aquí.
"""

from __future__ import annotations

from urllib.parse import urlencode

import httpx

TIMEOUT_CORTO_S = 15.0
TIMEOUT_SIMULACION_S = 600.0


class ErrorServidor(Exception):
    """Error devuelto por el servidor o al comunicarse con él, listo para mostrar al usuario."""

    def __init__(self, mensaje: str, errores: list[str] | None = None, status_code: int | None = None):
        self.mensaje = mensaje
        self.errores = list(errores or [])
        self.status_code = status_code
        super().__init__(self.texto_usuario())

    def texto_usuario(self) -> str:
        if not self.errores:
            return self.mensaje
        if len(self.errores) == 1 and self.errores[0] in self.mensaje:
            return self.mensaje
        detalle = "\n".join(f"• {e}" for e in self.errores)
        return f"{self.mensaje}:\n{detalle}" if self.mensaje else detalle


class ErrorConexion(ErrorServidor):
    """El servidor no respondió o tardó demasiado."""


class RecursoNoEncontrado(ErrorServidor):
    """El recurso pedido no existe en el servidor (404)."""


def _extraer_error(respuesta: httpx.Response) -> tuple[str, list[str]]:
    """Extrae `mensaje` y `errores` del `detail` de FastAPI sin exponer códigos HTTP."""
    try:
        datos = respuesta.json()
    except ValueError:
        texto = respuesta.text.strip()
        return (texto or "El servidor devolvió una respuesta inesperada."), []

    detail = datos.get("detail") if isinstance(datos, dict) else None
    if isinstance(detail, dict):
        mensaje = str(detail.get("mensaje") or "Solicitud inválida")
        errores = [str(e) for e in (detail.get("errores") or [])]
        return mensaje, errores
    if isinstance(detail, str):
        return detail, []
    if isinstance(detail, list):
        errores = []
        for item in detail:
            if isinstance(item, dict):
                loc = ".".join(str(p) for p in item.get("loc", []) if p != "body")
                msg = str(item.get("msg") or item)
                errores.append(f"{loc}: {msg}" if loc else msg)
            else:
                errores.append(str(item))
        return "Parámetros inválidos", errores
    return "El servidor devolvió un error.", []


class ClienteHarvest:
    """Frontera HTTP entre el bot de Telegram y el servidor FastAPI de harvest_sim."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        client: httpx.AsyncClient | None = None,
        timeout_corto: float = TIMEOUT_CORTO_S,
        timeout_simulacion: float = TIMEOUT_SIMULACION_S,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_corto = timeout_corto
        self.timeout_simulacion = timeout_simulacion
        self._propio = client is None
        self._client = client or httpx.AsyncClient(
            base_url=self.base_url,
            transport=transport,
            timeout=timeout_corto,
        )

    async def __aenter__(self) -> ClienteHarvest:
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.cerrar()

    async def cerrar(self) -> None:
        if self._propio:
            await self._client.aclose()

    async def _pedir(
        self,
        metodo: str,
        ruta: str,
        *,
        params: dict | None = None,
        json_body: dict | None = None,
        timeout: float | None = None,
        crudo: bool = False,
    ) -> dict | bytes:
        """Hace la petición y devuelve el JSON, o los bytes de la respuesta con `crudo=True` (páginas HTML)."""
        try:
            respuesta = await self._client.request(
                metodo,
                ruta,
                params=params,
                json=json_body,
                timeout=timeout or self.timeout_corto,
            )
        except httpx.TimeoutException as exc:
            raise ErrorConexion(
                "El servidor tardó demasiado en responder. Si pediste un campo grande, "
                "intenta de nuevo o usa /recomendar para seguir el avance."
            ) from exc
        except httpx.HTTPError as exc:
            raise ErrorConexion(
                "No pude conectar con el servidor de harvest_sim. "
                "Verifica que esté encendido (`bash scripts/servidor.sh`)."
            ) from exc

        if respuesta.status_code == 404:
            mensaje, errores = _extraer_error(respuesta)
            raise RecursoNoEncontrado(mensaje, errores, status_code=404)
        if respuesta.status_code >= 400:
            mensaje, errores = _extraer_error(respuesta)
            raise ErrorServidor(mensaje, errores, status_code=respuesta.status_code)
        if crudo:
            if respuesta.status_code == 202:
                raise ErrorServidor("El dashboard todavía no está listo; la recomendación sigue corriendo.",
                                    status_code=202)
            return respuesta.content

        try:
            return respuesta.json()
        except ValueError as exc:
            raise ErrorServidor("La respuesta del servidor no es un JSON válido.") from exc

    # ------------------------------------------------------------------ rutas

    async def salud(self) -> dict:
        """GET /api/salud"""
        return await self._pedir("GET", "/api/salud")

    async def escenarios(self) -> dict:
        """GET /api/escenarios"""
        return await self._pedir("GET", "/api/escenarios")

    async def correr_escenario(
        self,
        nombre: str,
        estrategia: str | None = None,
        seed: int | None = None,
    ) -> dict:
        """GET /api/escenarios/{nombre}/trace"""
        params: dict = {}
        if estrategia is not None:
            params["estrategia"] = estrategia
        if seed is not None:
            params["seed"] = seed
        return await self._pedir(
            "GET",
            f"/api/escenarios/{nombre}/trace",
            params=params or None,
            timeout=self.timeout_simulacion,
        )

    async def limites_campo(self) -> dict:
        """GET /api/campos/limites"""
        return await self._pedir("GET", "/api/campos/limites")

    async def simular_campo(
        self,
        largo_m: float,
        ancho_m: float,
        cosechadoras: int,
        carros: int,
        *,
        seed: int = 0,
        estrategia: str | None = None,
    ) -> dict:
        """POST /api/simulaciones con un campo rectangular generado."""
        cuerpo: dict = {
            "campo": {"largo_m": largo_m, "ancho_m": ancho_m},
            "cosechadoras": cosechadoras,
            "carros": carros,
            "seed": seed,
        }
        if estrategia is not None:
            cuerpo["estrategia"] = estrategia
        return await self._pedir(
            "POST",
            "/api/simulaciones",
            json_body=cuerpo,
            timeout=self.timeout_simulacion,
        )

    async def economia_campo(
        self,
        largo_m: float,
        ancho_m: float,
        cosechadoras: int,
        carros: int,
        *,
        seed: int = 0,
        estrategia: str | None = None,
        modo: str = "hora",
    ) -> dict:
        """POST /api/economia con un campo rectangular generado (aprovecha la caché del servidor)."""
        cuerpo: dict = {
            "campo": {"largo_m": largo_m, "ancho_m": ancho_m},
            "cosechadoras": cosechadoras,
            "carros": carros,
            "seed": seed,
            "modo": modo,
        }
        if estrategia is not None:
            cuerpo["estrategia"] = estrategia
        return await self._pedir(
            "POST",
            "/api/economia",
            json_body=cuerpo,
            timeout=self.timeout_simulacion,
        )

    async def crear_recomendacion(
        self,
        largo_m: float,
        ancho_m: float,
        *,
        plazo_dias: int | None = None,
        max_cosechadoras: int = 4,
        max_carros: int = 4,
        seeds: int = 3,
        modo: str = "hora",
    ) -> dict:
        """POST /api/recomendaciones"""
        cuerpo: dict = {
            "campo": {"largo_m": largo_m, "ancho_m": ancho_m},
            "max_cosechadoras": max_cosechadoras,
            "max_carros": max_carros,
            "seeds": seeds,
            "modo": modo,
        }
        if plazo_dias is not None:
            cuerpo["plazo_dias"] = plazo_dias
        return await self._pedir("POST", "/api/recomendaciones", json_body=cuerpo)

    async def estado_recomendacion(self, rid: str) -> dict:
        """GET /api/recomendaciones/{id}"""
        return await self._pedir("GET", f"/api/recomendaciones/{rid}")

    # ------------------------------------------------------------------ dashboards (HTML autocontenido)

    async def dashboard_simulacion(
        self,
        largo_m: float,
        ancho_m: float,
        cosechadoras: int,
        carros: int,
        *,
        seed: int = 0,
        estrategia: str | None = None,
        modo: str = "hora",
    ) -> bytes:
        """GET /dashboard/simulacion: la página con las gráficas incrustadas (base64), lista para mandarla como archivo."""
        params: dict = {"largo_m": largo_m, "ancho_m": ancho_m, "cosechadoras": cosechadoras, "carros": carros,
                        "seed": seed, "modo": modo}
        if estrategia is not None:
            params["estrategia"] = estrategia
        return await self._pedir("GET", "/dashboard/simulacion", params=params, timeout=self.timeout_simulacion,
                                 crudo=True)

    async def dashboard_recomendacion(self, rid: str) -> bytes:
        """GET /dashboard/{id}: solo cuando la recomendación terminó (antes el servidor responde 202)."""
        return await self._pedir("GET", f"/dashboard/{rid}", crudo=True)

    # ------------------------------------------------------------------ ligas

    def url_trace(
        self,
        nombre: str,
        estrategia: str | None = None,
        seed: int | None = None,
    ) -> str:
        params: dict = {}
        if estrategia is not None:
            params["estrategia"] = estrategia
        if seed is not None:
            params["seed"] = seed
        query = f"?{urlencode(params)}" if params else ""
        return f"{self.base_url}/api/escenarios/{nombre}/trace{query}"

    def url_dashboard_simulacion(
        self,
        largo_m: float,
        ancho_m: float,
        cosechadoras: int,
        carros: int,
        *,
        seed: int = 0,
        estrategia: str | None = None,
        modo: str = "hora",
    ) -> str:
        params: dict = {
            "largo_m": largo_m,
            "ancho_m": ancho_m,
            "cosechadoras": cosechadoras,
            "carros": carros,
            "seed": seed,
            "modo": modo,
        }
        if estrategia is not None:
            params["estrategia"] = estrategia
        return f"{self.base_url}/dashboard/simulacion?{urlencode(params)}"

    def url_dashboard_recomendacion(self, rid: str) -> str:
        return f"{self.base_url}/dashboard/{rid}"
