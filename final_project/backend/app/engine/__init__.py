"""Motor de anomalías (funciones puras, sin BD).

- ``stats``: mediana, MAD, z robusto, Theil-Sen.
- ``baseline``: referencia personal, calidad y referencia híbrida.
- ``detectors``: nivel, cambio, tendencia y crisis.
- ``core.run_engine``: pasada día a día que combina todo.
- ``service``: puente con la BD (lo usan los routers).
- ``synthetic``: escenarios sintéticos para el benchmark y las pruebas.
"""
