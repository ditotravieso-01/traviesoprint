/* ============================================================
   INVENTARIO · IMPORTAR PRODUCTOS
   Funcionamiento de: importar productos
   Plantilla: modulos/inventario/templates/importar_productos.html
   ============================================================ */
document.addEventListener('DOMContentLoaded', function() {
    const dropZone = document.getElementById('dropZone');
    const input = document.getElementById('archivoInput');
    const fileNameText = document.getElementById('dropFileNameText');
    const submitBtn = document.getElementById('importSubmitBtn');
    const form = document.getElementById('importForm');

    function actualizarDropZone() {
        const file = input.files && input.files[0];
        if (file) {
            fileNameText.textContent = file.name;
            dropZone.classList.add('has-file');
            dropZone.classList.remove('has-error');
            submitBtn.disabled = false;
        } else {
            fileNameText.textContent = '—';
            dropZone.classList.remove('has-file');
            submitBtn.disabled = true;
        }
    }

    function validarArchivo(file) {
        if (!file) return false;
        const ext = file.name.split('.').pop().toLowerCase();
        if (!['xlsx', 'xls'].includes(ext)) {
            alert('Formato no soportado. Usa archivos .xlsx o .xls');
            return false;
        }
        if (file.size > 10 * 1024 * 1024) {
            alert('El archivo es demasiado grande. Máximo 10 MB.');
            return false;
        }
        return true;
    }

    // Prevenir comportamiento por defecto del navegador
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
        });
    });

    // Efecto hover
    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'));
    });
    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'));
    });

    // Manejar drop
    dropZone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files && files.length > 0) {
            const file = files[0];
            if (!validarArchivo(file)) return;
            try {
                const dt = new DataTransfer();
                dt.items.add(file);
                input.files = dt.files;
            } catch (err) {
                console.warn('No se pudo asignar el archivo al input:', err);
                return;
            }
            actualizarDropZone();
        }
    });

    // Manejar cambio del input (click normal)
    input.addEventListener('change', function() {
        const file = this.files[0];
        if (file && !validarArchivo(file)) {
            this.value = '';
        }
        actualizarDropZone();
    });

    // Validación final antes de enviar
    form.addEventListener('submit', function(e) {
        if (!input.files || input.files.length === 0) {
            e.preventDefault();
            alert('Selecciona un archivo Excel antes de importar.');
            return false;
        }
        if (!validarArchivo(input.files[0])) {
            e.preventDefault();
            return false;
        }
    });

    actualizarDropZone();
});
