# app/static

Archivos que el navegador descarga tal cual. En `css/` y `js/` no hay archivos sueltos, solo carpetas.

```
css/base/              lo que usa toda la app: style.css, fonts.css (web) y fonts-pdf.css (PDF de órdenes)
css/<modulo>/          un archivo por pantalla: <pantalla>.css
js/comun/              lo que usa toda la app: csrf.js (añade el token CSRF a fetch, XHR y formularios)
js/<modulo>/           un archivo por pantalla: <pantalla>.js
img/                   logo, favicon y fondo de login por defecto
fonts/                 fuentes locales (ver fonts/README.md)
vendor/                librerías de terceros, sin internet (ver vendor/README.md)
uploads/               archivos subidos desde la app (logo, fondo de login, favoritos, órdenes); los de órdenes y favoritos no se versionan
```

**Nombres:** la carpeta se llama como el módulo y el archivo como su plantilla. Ejemplo: `css/inventario/movimientos.css` y `js/inventario/movimientos.js` son de `modulos/inventario/templates/movimientos.html`.

**Reglas:**
- Cada archivo empieza con una cabecera: qué pantalla lo usa y sus secciones.
- Los `.css` y `.js` no llevan Jinja. Los datos de Python llegan por `<script type="application/json">` o por atributos `data-*`.
- Nada se carga de internet.
