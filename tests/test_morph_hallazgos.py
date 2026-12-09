"""Prueba de revisión (Actividad 12): un defecto del morph que las pruebas del PR no ven.

test_el_morph_es_continuo calcula su tolerancia con el mayor salto entre dos
fotogramas seguidos, así que acepta cualquier salto que ya esté en los datos.
Esta prueba compara cada paso del slider contra los demás pasos.
"""

import math
import statistics

import pytest

PASO_SLIDER = 0.01  # el slider del visor avanza de 0.01 en 0.01
VECES_LA_MEDIANA = 5


def vertices(cliente, t):
    r = cliente.post("/operaciones/morph", json={"t": round(t, 2), "resolucion": 100})
    assert r.status_code == 200, r.text
    return r.json()["vertices"]


def desplazamiento_max(a, b) -> float:
    return max(math.dist(p, q) for p, q in zip(a, b, strict=True))


@pytest.mark.xfail(
    strict=True,
    reason="Hallazgo de revisión: entre t = 0.74 y 0.75 la malla salta (fotogramas 30 → 31)",
)
def test_ningun_paso_del_slider_mueve_la_malla_mucho_mas_que_los_demas(cliente):
    pasos = int(round(1 / PASO_SLIDER))
    anterior = vertices(cliente, 0)
    saltos = []
    for k in range(1, pasos + 1):
        actual = vertices(cliente, k * PASO_SLIDER)
        saltos.append(desplazamiento_max(anterior, actual))
        anterior = actual

    mediana = statistics.median(saltos)
    peor = max(saltos)
    t_peor = (saltos.index(peor) + 1) * PASO_SLIDER
    assert peor <= VECES_LA_MEDIANA * mediana, (
        f"el paso hasta t = {t_peor:.2f} mueve un vértice {peor:.2f} unidades; "
        f"la mediana de los pasos es {mediana:.2f} ({peor / mediana:.0f} veces más)"
    )
