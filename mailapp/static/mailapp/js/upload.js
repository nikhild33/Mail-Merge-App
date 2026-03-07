document.addEventListener('DOMContentLoaded', function () {

    // Initialize Select2 (Search + Type enabled)
    $('#categorySelect').select2({
        placeholder: "Select or type category",
        tags: true,
        allowClear: true,
        width: '100%'
    });

    // File validation
    const fileInput = document.querySelector('input[name="file"]');
    const form = document.querySelector('form');

    function isValidDocx(file) {
        return file.name.toLowerCase().endsWith('.docx');
    }

    if (fileInput) {
        fileInput.addEventListener('change', function () {
            const file = this.files[0];
            if (file && !isValidDocx(file)) {
                alert("Only .docx files allowed.");
                this.value = '';
            }
        });
    }

    if (form) {
        form.addEventListener('submit', function (e) {
            const file = fileInput.files[0];

            if (!file) {
                e.preventDefault();
                alert("Please select a file.");
                return;
            }

            if (!isValidDocx(file)) {
                e.preventDefault();
                alert("Only .docx files allowed.");
                fileInput.value = '';
                return;
            }

            const btn = document.querySelector('.submit-btn');
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Uploading...';
            btn.disabled = true;
        });
    }

});