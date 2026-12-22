(function() {
    const dropzone = document.getElementById('dropzone');
    const input = document.getElementById('archivoInput');
    const dropTitle = document.getElementById('dropTitle');
    const dropHint = document.getElementById('dropHint');
    const importBtn = document.getElementById('importBtn');

    if (!dropzone || !input) return;

    function formatBytes(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
    }

    function updateDropzone(file) {
        if (!file) {
            dropzone.classList.remove('has-file');
            dropTitle.textContent = 'Arrastra tu archivo aquí o haz clic para seleccionar';
            dropHint.textContent = 'Formatos soportados: .xlsx, .xls';
            importBtn.disabled = true;
            return;
        }
        dropzone.classList.add('has-file');
        dropTitle.textContent = file.name;
        dropHint.textContent = formatBytes(file.size) + ' · listo para importar';
        importBtn.disabled = false;
    }

    input.addEventListener('change', function() {
        updateDropzone(this.files[0]);
    });

    ['dragenter', 'dragover'].forEach(evt => {
        dropzone.addEventListener(evt, function(e) {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        });
    });
    ['dragleave', 'drop'].forEach(evt => {
        dropzone.addEventListener(evt, function(e) {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        });
    });
    dropzone.addEventListener('drop', function(e) {
        const files = e.dataTransfer.files;
        if (files && files.length > 0) {
            const file = files[0];
            const ext = file.name.split('.').pop().toLowerCase();
            if (ext === 'xlsx' || ext === 'xls') {
                input.files = files;
                updateDropzone(file);
            } else {
                dropTitle.textContent = 'Formato no soportado';
                dropHint.textContent = 'Solo se aceptan archivos .xlsx o .xls';
                dropzone.classList.remove('has-file');
                importBtn.disabled = true;
            }
        }
    });
})();
