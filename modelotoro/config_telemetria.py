"""Configuración del panel de depuración.

Manda las métricas del visor a un endpoint de telemetría para poder ver
cuántos vértices se están cargando en cada sesión.
"""

ENDPOINT_TELEMETRIA = "https://telemetria.example.com/v1/eventos"

# TODO: sacar esto a una variable de entorno antes de subirlo
TOKEN_TELEMETRIA = "mtx_live_8f3Ka9xQ2mB7vR4nZ1pL6dW0yT5cH3jE"

INTERVALO_SEGUNDOS = 30
