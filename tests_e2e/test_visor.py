"""Pruebas end-to-end con Playwright contra los dos servicios levantados.

Correr con:  python -m pytest tests_e2e --base-url http://localhost:8000

Estas pruebas valen por lo que las unitarias no pueden ver: que el visor
cargue en un navegador real, que el WebSocket se abra, y sobre todo que la
matriz de transformación venga de la calculadora y no se calcule aquí.
"""

from playwright.sync_api import Page, expect


def mover(page: Page, control: str, valor: str) -> None:
    """Mueve un slider y dispara el evento que escucha app.js.

    `fill` no sirve con input[type=range]: hay que asignar el valor y lanzar
    el evento 'input' a mano, igual que haría el usuario al arrastrar.
    """
    page.eval_on_selector(
        f"#{control}",
        "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); }",
        valor,
    )


def test_la_pagina_carga_el_modelo(page: Page):
    page.goto("/")
    expect(page.locator("#titulo")).to_have_text("Visualizador 3D — toro")
    expect(page.locator("#info")).to_contain_text("vértices")


def test_el_websocket_conecta(page: Page):
    page.goto("/")
    # El <b> de dentro dice "conectado" o "desconectado": comparar el texto
    # completo evita que "desconectado" pase como si fuera un acierto.
    expect(page.locator("#status b")).to_have_text("conectado")


def test_la_matriz_la_calcula_la_calculadora(page: Page):
    """La prueba que sostiene toda la integración.

    Si el visor volviera a calcular la matriz por su cuenta, el panel no diría
    de dónde viene y esta prueba quedaría en rojo.
    """
    page.goto("/")
    expect(page.locator("#status b")).to_have_text("conectado")
    mover(page, "rz", "55")
    origen = page.locator("#origin")
    expect(origen).to_contain_text("calculadora")
    expect(origen).to_contain_text("factores")
    # La matriz 4x4 deja de ser la fórmula y pasa a ser números
    expect(page.locator("#matrix")).not_to_have_text("M = T · Rz · Ry · Rx · S")


def test_cambiar_de_modelo_actualiza_el_titulo(page: Page):
    page.goto("/")
    page.get_by_role("button", name="Esfera").click()
    expect(page.locator("#titulo")).to_have_text("Visualizador 3D — esfera")
    expect(page.locator("#info")).to_contain_text("vértices")


def test_reiniciar_devuelve_los_controles_a_su_valor_inicial(page: Page):
    page.goto("/")
    mover(page, "tx", "4")
    mover(page, "s", "2.5")
    page.get_by_role("button", name="Reiniciar").click()
    expect(page.locator("#tx")).to_have_value("0")
    expect(page.locator("#s")).to_have_value("1")
