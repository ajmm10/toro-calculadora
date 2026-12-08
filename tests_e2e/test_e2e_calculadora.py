"""E2E de la calculadora (equivale a tests/test_calculadora.py).

La transformación se prueba de punta a punta: deslizadores del navegador →
WebSocket del visor → calculadora → matriz pintada en la página. El resto de
los endpoints no tienen interfaz, así que se prueban con la API de peticiones
de Playwright contra la calculadora real.
"""

from playwright.sync_api import APIRequestContext, Page, expect

def matriz_en_pantalla(page: Page) -> list[list[float]]:
    texto = page.locator("#matrix").inner_text()
    return [[float(v) for v in fila.split()] for fila in texto.strip().splitlines()]


def mover(page: Page, deslizador: str, valor: float) -> None:
    page.locator(f"#{deslizador}").fill(str(valor))


def test_health(playwright, calc_url):
    api: APIRequestContext = playwright.request.new_context()
    r = api.get(f"{calc_url}/health")
    assert r.status == 200
    assert r.json()["estado"] == "ok"
    api.dispose()


def test_el_visor_recibe_la_matriz_de_la_calculadora(visor: Page):
    expect(visor.locator("#origin")).to_contain_text("calculadora")
    expect(visor.locator("#origin")).to_contain_text("5 factores")
    # Sin mover nada, la matriz es la identidad.
    identidad = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    assert matriz_en_pantalla(visor) == identidad


def test_transformacion_rota_y_escala(visor: Page):
    mover(visor, "tx", 1)
    mover(visor, "rz", 90)
    mover(visor, "s", 2)
    esperado = [[0, -2, 0, 1], [2, 0, 0, 0], [0, 0, 2, 0], [0, 0, 0, 1]]

    def coincide() -> bool:
        m = matriz_en_pantalla(visor)
        return all(abs(v - e) < 1e-3
                   for fila, fe in zip(m, esperado, strict=True)
                   for v, e in zip(fila, fe, strict=True))

    # La respuesta llega por WebSocket: se espera hasta 5 s a que se pinte.
    for _ in range(50):
        if coincide():
            break
        visor.wait_for_timeout(100)
    assert coincide(), matriz_en_pantalla(visor)
    # Las etiquetas de los deslizadores reflejan los valores enviados.
    expect(visor.locator("#rz + output")).to_have_text("90.0")
    expect(visor.locator("#s + output")).to_have_text("2.00")


def test_reiniciar_vuelve_a_la_identidad(visor: Page):
    mover(visor, "tx", 3)
    expect(visor.locator("#matrix")).to_contain_text("3.000")
    visor.locator("#reset").click()
    expect(visor.locator("#matrix")).not_to_contain_text("3.000")
    expect(visor.locator("#tx + output")).to_have_text("0.0")


def test_multiplicar_por_id(playwright, calc_url, nombre_unico):
    api = playwright.request.new_context(base_url=calc_url)
    a = api.post("/matrices", data={"nombre": nombre_unico("A"), "datos": [[1, 2], [3, 4]]}).json()
    b = api.post("/matrices", data={"nombre": nombre_unico("B"), "datos": [[5, 6], [7, 8]]}).json()
    r = api.post(f"/operaciones/multiplicar?id1={a['id']}&id2={b['id']}")
    assert r.json()["resultado"] == [[19, 22], [43, 50]]
    api.dispose()


def test_cadena_con_dimensiones_incompatibles_da_400(playwright, calc_url):
    api = playwright.request.new_context(base_url=calc_url)
    r = api.post("/operaciones/multiplicar-cadena",
                 data={"matrices": [[[1, 2, 3]], [[1, 2], [3, 4]]]})
    assert r.status == 400
    api.dispose()


def test_matriz_demasiado_grande_se_rechaza(playwright, calc_url):
    api = playwright.request.new_context(base_url=calc_url)
    r = api.post("/matrices", data={"nombre": "G", "datos": [[1.0] * 51] * 51})
    assert r.status == 422
    api.dispose()


def test_repositorio_de_matrices_tiene_tope(playwright, servicios_aislados):
    api = playwright.request.new_context(base_url=servicios_aislados["calculadora"])
    for i in range(100):
        api.post("/matrices", data={"nombre": f"M{i}", "datos": [[1]]})
    r = api.post("/matrices", data={"nombre": "sobra", "datos": [[1]]})
    assert r.status == 409
    api.dispose()
