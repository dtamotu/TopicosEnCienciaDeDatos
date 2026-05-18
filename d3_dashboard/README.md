# YJMob100K D3 Dashboard

Esta versión usa D3.js para visualizar los CSV agregados que ya existen en `cache_yjmob`.
El procesamiento pesado sigue viviendo en Python, para no cargar los CSV crudos en el navegador.

## Ejecutar

Desde la raíz del proyecto:

```powershell
python serve_d3_dashboard.py
```

Luego abre:

```text
http://127.0.0.1:8051/d3_dashboard/
```

No conviene abrir `index.html` con doble clic porque el navegador suele bloquear `fetch()` sobre archivos locales.
