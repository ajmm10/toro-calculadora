"""E2E del morph dona → taza (equivale a tests/test_morph.py y
tests/test_visor_morph.py).

Se mueve el deslizador `t` en el navegador y se revisa lo que viaja por
/ws/morph: que el visor solo releva los vértices que calculó la calculadora,
que el navegador respeta su límite de 25 mensajes por segundo y que los
mensajes inválidos o de otro origen no pasan.
"""

import json
import math
import time

import pytest
from playwright.sync_api import Page, expect

from e2e_utils import TraficoWS, abrir_morph, abrir_pagina_ajena, abrir_visor


def mover_t(page: Page, valor: float) -> None:
    page.locator("#t").fill(str(valor))


def esperar_t(page: Page, valor: float) -> None:
    expect(page.locator("#morph-estado")).to_contain_text(f"t = {valor:.2f}", timeout=10_000)


def vertices_de_la_calculadora(playwright, calc_url: str, t: float) -> list[float]:
    api = playwright.request.new_context()
    r = api.post(f"{calc_url}/operaciones/morph", data={"t": t, "resolucion": 100})
    assert r.status == 200, r.text()
    plano = [c for v in r.json()["vertices"] for c in v]
    api.dispose()
    return plano


def test_el_panel_solo_aparece_en_el_morph(page: Page, trafico: TraficoWS):
    abrir_visor(page)
    expect(page.locator("#morph-panel")).to_be_hidden()
    page.locator("button[data-modelo='morph']").click()
    expect(page.locator("#morph-panel")).to_be_visible()
    expect(page.locator("#titulo")).to_contain_text("dona → taza")


def test_al_abrir_pide_t0_y_recibe_10000_vertices(visor_morph: Page, trafico: TraficoWS):
    esperar_t(visor_morph, 0)
    res = trafico.ultimo_morph()
    assert res["origen"] == "calculadora"
    assert res["count"] == 10_000
    assert len(res["vertices"]) == 30_000


def test_relevo_devuelve_los_vertices_de_la_calculadora(
    visor_morph: Page, trafico: TraficoWS, playwright, calc_url
):
    mover_t(visor_morph, 0.4)
    expect(visor_morph.locator("#t-out")).to_have_text("0.40")
    esperar_t(visor_morph, 0.4)
    recibido = trafico.ultimo_morph()["vertices"]
    esperado = vertices_de_la_calculadora(playwright, calc_url, 0.4)
    # El visor redondea a 5 decimales.
    assert max(abs(a - b) for a, b in zip(recibido, esperado, strict=True)) < 1e-4


@pytest.mark.parametrize("t", [0, 0.5, 1])
def test_extremos_y_mitad(visor_morph: Page, trafico: TraficoWS, t):
    if t != 0:
        mover_t(visor_morph, t)
    esperar_t(visor_morph, t)
    res = trafico.ultimo_morph()
    assert res["t"] == pytest.approx(t)
    assert all(math.isfinite(c) for c in res["vertices"])


def test_el_morph_cambia_la_forma(visor_morph: Page, trafico: TraficoWS):
    esperar_t(visor_morph, 0)
    dona = trafico.ultimo_morph()["vertices"]
    mover_t(visor_morph, 1)
    esperar_t(visor_morph, 1)
    taza = trafico.ultimo_morph()["vertices"]
    assert max(abs(a - b) for a, b in zip(dona, taza, strict=True)) > 0.1


def test_el_deslizador_no_sale_de_0_a_1(visor_morph: Page):
    # La calculadora rechaza t fuera de rango (422); el navegador ni lo envía.
    visor_morph.locator("#t").evaluate(
        "(s) => { s.value = 5; s.dispatchEvent(new Event('input')); }"
    )
    expect(visor_morph.locator("#t")).to_have_value("1")
    esperar_t(visor_morph, 1)


def test_url_abre_el_morph_en_un_t(page: Page, trafico: TraficoWS):
    abrir_morph(page, "/view?modelo=morph&t=0.7")
    expect(page.locator("#t-out")).to_have_text("0.70")
    esperar_t(page, 0.7)


def test_la_animacion_mueve_t(visor_morph: Page, trafico: TraficoWS):
    esperar_t(visor_morph, 0)
    visor_morph.locator("#morph-anim").click()
    expect(visor_morph.locator("#morph-anim")).to_have_class("on")
    visor_morph.wait_for_timeout(1_500)
    assert float(visor_morph.locator("#t-out").inner_text()) > 0
    expect(visor_morph.locator("#morph-estado")).not_to_contain_text("t = 0.00")
    visor_morph.locator("#morph-anim").click()
    expect(visor_morph.locator("#morph-anim")).not_to_have_class("on")


def test_el_navegador_envia_a_lo_mas_25_mensajes_por_segundo(
    visor_morph: Page, trafico: TraficoWS
):
    esperar_t(visor_morph, 0)
    trafico.enviados["morph"].clear()
    inicio = time.monotonic()
    # 200 movimientos del deslizador en ~1 s, mucho más rápido que 25/s.
    visor_morph.evaluate("""async () => {
        const s = document.getElementById('t');
        for (let i = 1; i <= 200; i++) {
            s.value = (i / 200).toFixed(3);
            s.dispatchEvent(new Event('input'));
            await new Promise(r => setTimeout(r, 5));
        }
    }""")
    visor_morph.wait_for_timeout(500)
    duracion = time.monotonic() - inicio
    enviados = trafico.enviados["morph"]
    assert 0 < len(enviados) <= math.ceil(duracion * 25) + 1, (len(enviados), duracion)
    # Nunca se pierde el último valor: el último mensaje lleva t = 1.
    assert json.loads(enviados[-1][1])["t"] == pytest.approx(1)


@pytest.mark.parametrize("mensaje", [{}, {"t": "hola"}, {"t": None}, {"t": "nan"}])
def test_mensajes_sin_t_valido_reciben_error(visor_morph: Page, mensaje):
    """Un cliente propio en el mismo origen: el visor contesta con error."""
    res = visor_morph.evaluate(
        """(mensaje) => new Promise((ok, mal) => {
            const ws = new WebSocket(location.origin.replace(/^http/, 'ws') + '/ws/morph');
            ws.onopen = () => ws.send(JSON.stringify(mensaje));
            ws.onmessage = (e) => { ok(JSON.parse(e.data)); ws.close(); };
            ws.onclose = () => mal(new Error('se cerró sin responder'));
            setTimeout(() => mal(new Error('sin respuesta')), 5000);
        })""",
        mensaje,
    )
    assert res["origen"] == "error"


def test_t_fuera_de_rango_lo_rechaza_la_calculadora(visor_morph: Page):
    res = visor_morph.evaluate(
        """() => new Promise((ok, mal) => {
            const ws = new WebSocket(location.origin.replace(/^http/, 'ws') + '/ws/morph');
            ws.onopen = () => ws.send(JSON.stringify({t: 5}));
            ws.onmessage = (e) => { ok(JSON.parse(e.data)); ws.close(); };
            setTimeout(() => mal(new Error('sin respuesta')), 5000);
        })"""
    )
    assert res["origen"] == "error"
    assert "422" in res["error"]


def test_origen_no_permitido_no_puede_abrir_el_socket(page: Page, base_url, origen_ajeno):
    """Una página de otro sitio intenta abrir /ws/morph desde el navegador."""
    abrir_pagina_ajena(page, origen_ajeno)
    resultado = page.evaluate(
        """(visor) => new Promise((ok) => {
            const ws = new WebSocket(visor.replace(/^http/, 'ws') + '/ws/morph');
            ws.onopen = () => ok('abierto');
            ws.onclose = (e) => ok('cerrado:' + e.code);
            setTimeout(() => ok('sin respuesta'), 5000);
        })""",
        base_url,
    )
    # El visor rechaza el handshake (403), así que el socket nunca se abre.
    assert resultado.startswith("cerrado"), resultado
