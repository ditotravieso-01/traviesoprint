# Librerías de terceros (servidas en local)

TraviesoPrint tiene que funcionar en una red local sin internet, así que todas las
librerías de front-end se sirven desde aquí, en lugar de cargarse desde un CDN.

Estructura: `vendor/<librería>/<versión>/...`. Los archivos se descargaron tal cual
(sin modificar) el 2026-12-17. Para actualizar una librería, crea una carpeta con la
versión nueva, cambia las rutas en las plantillas y borra la carpeta antigua.

| Librería | Versión | Archivos | Origen | Licencia | Se usa en |
|---|---|---|---|---|---|
| Font Awesome Free | 6.5.1 | `css/all.min.css`, `webfonts/*.woff2`, `webfonts/*.ttf` | https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/ | Iconos CC BY 4.0, fuentes SIL OFL 1.1, código MIT | `setup_base.html`, `auth/templates/login.html` |
| Chart.js | 4.4.0 | `chart.umd.min.js` | https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/ | MIT | dashboard, detalle_cliente, panel_economico, panel_empleado, detalle_producto, inventario, merma, movimientos, workflow/board |
| SortableJS | 1.15.0 | `Sortable.min.js` | https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/ | MIT | dashboard, workflow/board |
| d3 | 7.9.2 | `d3.min.js` | https://cdn.jsdelivr.net/npm/d3@7.9.2/dist/ (la URL anterior, `d3js.org/d3.v7.min.js`, servía esta misma versión) | ISC | workflow/board |
| dagre | 0.8.5 | `dagre.min.js` | https://cdn.jsdelivr.net/npm/dagre@0.8.5/dist/ | MIT | workflow/board |
| FullCalendar (Standard Bundle) | 6.1.15 | `index.global.min.js` | https://cdn.jsdelivr.net/npm/fullcalendar@6.1.15/ | MIT | calendario |
| FullCalendar Core (idioma es) | 6.1.15 | `locales/es.global.min.js` | https://cdn.jsdelivr.net/npm/@fullcalendar/core@6.1.15/locales/ | MIT | calendario |
| pdf.js | 2.16.105 | `pdf.min.js`, `pdf.worker.min.js` | https://cdnjs.cloudflare.com/ajax/libs/pdf.js/2.16.105/ | Apache 2.0 | carteles, etiquetas, detalle_cliente, form_cliente, detalle_orden, form_orden |
| pdfmake | 0.2.7 | `pdfmake.min.js`, `vfs_fonts.js` | https://cdnjs.cloudflare.com/ajax/libs/pdfmake/0.2.7/ | MIT (`vfs_fonts.js` incluye Roboto, Apache 2.0) | carteles |

## Notas

- **FullCalendar 6.x** lleva el CSS dentro del JS: `main.min.css` no existe en esa versión (daba 404), así que se quitó la etiqueta `<link>`.
- **Idioma español de FullCalendar**: la URL antigua (`fullcalendar@6.1.15/locales/es.global.min.js`) también daba 404. El archivo correcto está en el paquete `@fullcalendar/core`.
- **Font Awesome**: `all.min.css` carga las fuentes con rutas relativas `../webfonts/`, así que hay que mantener las dos carpetas juntas.
- **pdf.js**: cada plantilla apunta `pdfjsLib.GlobalWorkerOptions.workerSrc` a `vendor/pdfjs/2.16.105/pdf.worker.min.js`.
