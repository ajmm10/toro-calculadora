"""Fixtures de las pruebas E2E con Playwright.

La sesión levanta su propia calculadora y su propio visor con uvicorn, en
puertos libres y con repositorios vacíos. Así las pruebas no dependen de
Docker ni ensucian las figuras de un `docker compose` que esté corriendo.

Para probar contra servicios que ya estén arriba (por ejemplo, el compose):

    E2E_VISOR_URL=http://localhost:8000 E2E_CALCULADORA_URL=http://localhost:8001 \\
        pytest tests_e2e

Las pruebas que llenan un repositorio hasta el tope usan siempre un par de
servicios propio y desechable (fixture `servicios_aislados`), para no dejar
lleno el repositorio que usan las demás pruebas.
"""

import contextlib
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import Page

from e2e_utils import TraficoWS, abrir_morph, abrir_visor

RAIZ = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Servicios
# ---------------------------------------------------------------------------

def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def esperar_salud(url: str, proceso: subprocess.Popen | None, segundos: float = 20) -> None:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if proceso is not None and proceso.poll() is not None:
            raise RuntimeError(f"el servicio terminó antes de responder en {url}")
        try:
            with urllib.request.urlopen(url, timeout=1) as r:  # noqa: S310 (URL local)
                if r.status == 200:
                    return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"{url} no respondió en {segundos} s")


def levantar(carpeta: str, puerto: int, env: dict[str, str]) -> subprocess.Popen:
    return subprocess.Popen(  # noqa: S603 (comando fijo, sin entrada del usuario)
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
         "--port", str(puerto), "--log-level", "warning"],
        cwd=RAIZ / carpeta,
        env={**os.environ, **env},
    )


@contextlib.contextmanager
def par_de_servicios():
    """Calculadora + visor nuevos, con repositorios vacíos."""
    p_calc, p_visor = puerto_libre(), puerto_libre()
    visor = f"http://localhost:{p_visor}"
    calc = f"http://127.0.0.1:{p_calc}"
    # Los dos servicios validan Origin contra esta lista: debe incluir el
    # origen desde el que el navegador abre el visor.
    origenes = f"{visor},http://127.0.0.1:{p_visor}"
    procesos = [
        levantar("calculadora_matrices", p_calc, {"ORIGENES_PERMITIDOS": origenes}),
        levantar("modelotoro", p_visor, {"ORIGENES_PERMITIDOS": origenes,
                                         "CALCULADORA_URL": calc}),
    ]
    try:
        esperar_salud(f"{calc}/health", procesos[0])
        esperar_salud(f"{visor}/", procesos[1])
        yield {"visor": visor, "calculadora": calc}
    finally:
        for p in procesos:
            p.terminate()
        for p in procesos:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


@pytest.fixture(scope="session")
def servicios():
    """URLs del visor y de la calculadora que comparten las pruebas."""
    visor = os.getenv("E2E_VISOR_URL")
    calc = os.getenv("E2E_CALCULADORA_URL")
    if visor and calc:
        visor, calc = visor.rstrip("/"), calc.rstrip("/")
        esperar_salud(f"{calc}/health", None)
        esperar_salud(f"{visor}/", None)
        yield {"visor": visor, "calculadora": calc}
        return
    with par_de_servicios() as urls:
        yield urls


@pytest.fixture
def servicios_aislados():
    """Un par propio para una sola prueba (las que llenan un repositorio)."""
    with par_de_servicios() as urls:
        yield urls


@pytest.fixture(scope="session")
def base_url(servicios):
    """`page.goto("/view")` se resuelve contra el visor."""
    return servicios["visor"]


@pytest.fixture(scope="session")
def calc_url(servicios):
    return servicios["calculadora"]


class _PaginaEnBlanco(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 (nombre de la API de http.server)
        cuerpo = b"<!doctype html><title>sitio ajeno</title>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def origen_ajeno():
    """Un sitio cualquiera en otro puerto: su origen no está en la lista blanca.

    Es un servidor real en 127.0.0.1 (no una ruta simulada de Playwright) para
    que Chrome lo trate como red local y no bloquee sus peticiones al visor por
    otra razón. Sirve una página en blanco y sin CSP.
    """
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _PaginaEnBlanco)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()


@pytest.fixture
def nombre_unico():
    """Los servicios viven toda la sesión: cada prueba usa nombres propios."""
    def hacer(base: str = "fig") -> str:
        return f"{base}{uuid.uuid4().hex[:8]}"
    return hacer


# ---------------------------------------------------------------------------
# Visor abierto en el navegador
# ---------------------------------------------------------------------------

@pytest.fixture
def trafico(page: Page) -> TraficoWS:
    t = TraficoWS()
    page.on("websocket", t.escuchar)
    return t


@pytest.fixture
def visor(page: Page, trafico: TraficoWS) -> Page:
    abrir_visor(page)
    return page


@pytest.fixture
def visor_morph(page: Page, trafico: TraficoWS) -> Page:
    abrir_morph(page)
    return page
