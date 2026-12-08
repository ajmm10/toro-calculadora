# Pruebas E2E (Playwright)

Prueban el visor en un navegador real, contra la calculadora real. Cada archivo
equivale a una de las pruebas de `tests/`:

| Archivo | Equivale a | Qué prueba desde el navegador |
|---|---|---|
| `test_e2e_calculadora.py` | `test_calculadora.py` | Deslizadores → matriz calculada por la calculadora y pintada en la página; endpoints sin interfaz vía API. |
| `test_e2e_morph.py` | `test_morph.py`, `test_visor_morph.py` | Deslizador `t`, vértices relevados por `/ws/morph`, límite de 25 mensajes/s, `?modelo=morph&t=…`, animación, mensajes inválidos y origen ajeno. |
| `test_e2e_figuras.py` | `test_figuras.py` | Guardar, idempotencia, mayúsculas, conflicto, nombres inválidos, lista de figuras, recarga y tope. |
| `test_e2e_hallazgos.py` | — | Hallazgos de la revisión del PR #2 (CSRF y JSON inválido), marcados `xfail(strict=True)`. |

## Instalación

```bash
pip install -r tests_e2e/requirements.txt
playwright install chromium
```

## Ejecución

Desde la raíz del repositorio:

```bash
pytest tests_e2e                  # Chromium sin ventana
pytest tests_e2e --headed         # con ventana, para ver lo que hace
pytest tests_e2e --slowmo 300     # más lento, para seguirlo
```

La sesión levanta su propia calculadora y su propio visor con uvicorn en
puertos libres, así que **no hace falta Docker** y no toca las figuras de un
`docker compose` que esté corriendo. Para probar contra servicios ya levantados:

```bash
E2E_VISOR_URL=http://localhost:8000 E2E_CALCULADORA_URL=http://localhost:8001 pytest tests_e2e
```

`pytest` a secas (sin carpeta) sigue corriendo solo las pruebas unitarias de
`tests/`, porque `pyproject.toml` define `testpaths = ["tests"]`.

## Resultado esperado en la rama del PR

```
38 passed, 2 xfailed
```

Los 2 `xfail` son los hallazgos 1 y 2: la prueba describe el comportamiento
correcto y hoy falla porque el problema existe. Cuando se corrija, pytest lo
reportará como `XPASS(strict)` y la corrida fallará para recordar que hay que
quitar la marca.
