// upload.js - Separate JavaScript file for Upload Template page

document.addEventListener('DOMContentLoaded', function () {

    // Initialize Select2 (Search + Type enabled)
    const categorySelect = $('#categorySelect');
    if (categorySelect.length) {
        categorySelect.select2({
            placeholder: "Select or type category",
            tags: true,
            allowClear: true,
            width: '100%'
        });
    }

    // File validation
    const fileInput = document.querySelector('input[name="file"]');
    const form = document.getElementById('uploadForm');
    const submitBtn = document.getElementById('submitBtn');

    function isValidDocx(file) {
        return file.name.toLowerCase().endsWith('.docx');
    }

    // File input change validation
    if (fileInput) {
        fileInput.addEventListener('change', function () {
            const file = this.files[0];
            if (file && !isValidDocx(file)) {
                alert("Only .docx files allowed.");
                this.value = '';
            }
        });
    }

    // Form submission validation and loading state
    if (form && submitBtn) {
        form.addEventListener('submit', function (e) {
            const file = fileInput ? fileInput.files[0] : null;
            
            // Validate file exists
            if (!file) {
                e.preventDefault();
                alert("Please select a file.");
                return;
            }

            // Validate file type
            if (!isValidDocx(file)) {
                e.preventDefault();
                alert("Only .docx files allowed.");
                if (fileInput) fileInput.value = '';
                return;
            }
            
            // Validate template name
            const templateName = document.querySelector('input[name="name"]');
            if (templateName && !templateName.value.trim()) {
                e.preventDefault();
                alert("Please enter a template name.");
                templateName.focus();
                return;
            }
            
            // Validate output prefix
            const outputPrefix = document.querySelector('input[name="output_prefix"]');
            if (outputPrefix && !outputPrefix.value.trim()) {
                e.preventDefault();
                alert("Please enter an output filename prefix.");
                outputPrefix.focus();
                return;
            }
            
            // Validate category
            const categoryValue = categorySelect.length ? categorySelect.val() : null;
            if (!categoryValue || categoryValue === '') {
                e.preventDefault();
                alert("Please select or enter a category.");
                return;
            }

            // Show loading state
            submitBtn.classList.add('loading');
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Uploading...';
            submitBtn.disabled = true;
        });
    }
    
    // Auto-dismiss any flash messages after 5 seconds
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
        setTimeout(() => {
            if (message && message.parentNode) {
                message.style.transition = 'opacity 0.3s ease';
                message.style.opacity = '0';
                setTimeout(() => {
                    if (message.parentNode) message.remove();
                }, 300);
            }
        }, 5000);
    });
    
    // Reset button state on page show (for bfcache)
    window.addEventListener('pageshow', function() {
        if (submitBtn) {
            submitBtn.classList.remove('loading');
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fas fa-upload"></i> Upload Template';
        }
    });
});