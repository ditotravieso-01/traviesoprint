    // Sincronizar inputs de color con los de texto
    document.getElementById('color_primario').addEventListener('input', function() {
        document.getElementById('color_primario_text').value = this.value;
    });
    document.getElementById('color_secundario').addEventListener('input', function() {
        document.getElementById('color_secundario_text').value = this.value;
    });
    document.getElementById('color_primario_text').addEventListener('input', function() {
        document.getElementById('color_primario').value = this.value;
    });
    document.getElementById('color_secundario_text').addEventListener('input', function() {
        document.getElementById('color_secundario').value = this.value;
    });
