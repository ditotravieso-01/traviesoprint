# Fuentes servidas en local

Para que TraviesoPrint funcione sin internet, las fuentes se sirven desde aquí en lugar de Google Fonts.

| Familia | Estilos | Pesos (eje variable) | Licencia |
|---|---|---|---|
| Inter | normal | 300–800 | SIL Open Font License 1.1 |
| Montserrat | normal | 500–700 | SIL Open Font License 1.1 |
| Playfair Display | normal, cursiva | 400–700 | SIL Open Font License 1.1 |

- Origen: `fonts.googleapis.com/css2` → archivos `.woff2` de `fonts.gstatic.com`, descargados sin modificar el 2026-12-17.
- Son **fuentes variables**: un archivo por familia, estilo y subconjunto cubre todos los pesos.
- Solo se incluyen los subconjuntos `latin` y `latin-ext`, que cubren español, inglés y el resto de idiomas europeos occidentales. Cirílico, griego y vietnamita no se usan.

## Dónde se usan

- `app/static/css/base/fonts.css`: las `@font-face` de la web, con rangos de peso y `unicode-range`. Lo enlazan `base.html`, `templates/login.html`, `setup_base.html` y `auth/templates/login.html`.
- `app/static/css/base/fonts-pdf.css`: las `@font-face` del PDF de órdenes, que genera WeasyPrint en el servidor. No llevan el descriptor `font-weight`, porque WeasyPrint no admite rangos y, si se fija un peso por regla, el grosor cambia respecto al PDF original. `pdf_orden.html` lo importa con una ruta relativa que se resuelve con `base_url = app/static/` (ver `generar_pdf` en `app/modulos/ordenes/__init__.py`).
