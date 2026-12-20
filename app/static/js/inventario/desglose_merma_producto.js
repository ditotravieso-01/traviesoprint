/* ============================================================
   INVENTARIO · DESGLOSE MERMA PRODUCTO
   Funcionamiento de: desglose de la merma de un producto (por orden y por línea, siempre expandido)
   Plantilla: modulos/inventario/templates/desglose_merma_producto.html
   ============================================================ */
// ============================================================
// Sin interactividad — el desglose se muestra siempre expandido.
// Solo se necesita el nombre del producto para futuras extensiones.
// ============================================================
console.log('[desglose-merma] Producto:', JSON.parse(document.getElementById('datos-desglose-merma').textContent).nombre);
