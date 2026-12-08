"""Utilidades compartidas por las pruebas E2E."""

import json
import time

from playwright.sync_api import Page, WebSocket, expect


class TraficoWS:
    """Mensajes enviados y recibidos por los WebSockets de la página."""

    def __init__(self) -> None:
        self.enviados: dict[str, list[tuple[float, str]]] = {"transform": [], "morph": []}
        self.recibidos: dict[str, list[str]] = {"transform": [], "morph": []}

    def escuchar(self, ws: WebSocket) -> None:
        clave = "morph" if ws.url.endswith("/ws/morph") else "transform"
        ws.on("framesent", lambda p: self.enviados[clave].append((time.monotonic(), p)))
        ws.on("framereceived", lambda p: self.recibidos[clave].append(p))

    def ultimo_morph(self) -> dict:
        return json.loads(self.recibidos["morph"][-1])


def abrir_visor(page: Page, ruta: str = "/view") -> None:
    page.goto(ruta)
    expect(page.locator("#info")).to_contain_text("vértices", timeout=15_000)
    expect(page.locator("#status")).to_contain_text("conectado")


def abrir_morph(page: Page, ruta: str = "/view?modelo=morph") -> None:
    abrir_visor(page, ruta)
    expect(page.locator("#morph-panel")).to_be_visible()
    expect(page.locator("#morph-estado")).to_contain_text("10000 vértices", timeout=15_000)



def abrir_pagina_ajena(page: Page, origen_ajeno: str) -> None:
    """Abre una página en blanco de un origen que no está en la lista blanca,
    como cualquier sitio que el usuario visite (fixture `origen_ajeno`)."""
    page.goto(f"{origen_ajeno}/")
