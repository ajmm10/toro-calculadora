"""Hallazgos de la revisión del PR #2, escritos como pruebas.

Cada prueba describe el comportamiento correcto. Hoy fallan porque el problema
existe, así que van marcadas `xfail(strict=True)`: cuando alguien lo corrija,
la prueba pasará, pytest lo reportará como XPASS y el `strict` hará fallar la
corrida para que se quite la marca.
"""

import pytest
from playwright.sync_api import Page

from e2e_utils import abrir_pagina_ajena


HALLAZGO_1 = "Hallazgo 1: CSRF a través del proxy /api/figuras"
HALLAZGO_2 = "Hallazgo 2: texto que no es JSON tumba /ws/morph"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=HALLAZGO_1)
def test_otro_sitio_no_puede_guardar_figuras(page: Page, base_url, calc_url, origen_ajeno,
                                            nombre_unico):
    """Una página de otro origen manda un POST `text/plain` sin preflight."""
    nombre = nombre_unico("csrf")
    abrir_pagina_ajena(page, origen_ajeno)
    estado = page.evaluate(
        """([visor, nombre]) => fetch(visor + '/api/figuras', {
            method: 'POST',
            mode: 'no-cors',
            headers: {'Content-Type': 'text/plain'},
            body: JSON.stringify({nombre, t: 0.5, resolucion: 100}),
        }).then(() => 'enviada')""",
        [base_url, nombre],
    )
    assert estado == "enviada"   # el navegador sí deja salir la petición
    page.wait_for_timeout(500)
    guardadas = page.request.get(f"{calc_url}/figuras").json()
    assert nombre not in [f["nombre"] for f in guardadas]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=HALLAZGO_2)
def test_texto_que_no_es_json_recibe_un_error(page: Page, base_url):
    page.goto("/view")
    res = page.evaluate(
        """() => new Promise((ok) => {
            const ws = new WebSocket(location.origin.replace(/^http/, 'ws') + '/ws/morph');
            ws.onopen = () => ws.send('hola');
            ws.onmessage = (e) => { ok(JSON.parse(e.data)); ws.close(); };
            ws.onclose = (e) => ok({origen: 'cerrado', code: e.code});
            setTimeout(() => ok({origen: 'sin respuesta'}), 5000);
        })"""
    )
    assert res["origen"] == "error", res
