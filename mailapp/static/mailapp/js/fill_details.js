document.addEventListener('DOMContentLoaded', function() {

    // ===== COMBOBOX DROPDOWN FUNCTIONALITY =====
    const comboboxWrappers = document.querySelectorAll('.combobox-wrapper');
    const dropdownMenus = document.querySelectorAll('.preset-menu');
    const dropdownItems = document.querySelectorAll('.preset-item');

    comboboxWrappers.forEach(wrapper => {
        const input = wrapper.querySelector('.combobox-input');
        const arrow = wrapper.querySelector('.combobox-arrow');
        const fieldName = wrapper.dataset.field;
        const dropdown = document.getElementById(`dropdown-${fieldName}`);

        if (arrow && dropdown) {
            arrow.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();

                dropdownMenus.forEach(menu => {
                    if (menu.id !== `dropdown-${fieldName}`) {
                        menu.classList.remove('show');
                    }
                });

                dropdown.classList.toggle('show');
            });

            document.addEventListener('click', function(event) {
                if (!event.target.closest('.combobox-wrapper')) {
                    dropdown.classList.remove('show');
                }
            });
        }
    });

    dropdownItems.forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();

            const value = this.dataset.value;
            const dropdown = this.closest('.preset-menu');

            if (dropdown) {
                const fieldName = dropdown.dataset.field;
                const input = document.getElementById(`${fieldName}_input`);

                if (input) {
                    input.value = value;
                    dropdown.classList.remove('show');
                    validateField(input);
                    input.dispatchEvent(new Event('input'));
                }
            }
        });
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            dropdownMenus.forEach(menu => menu.classList.remove('show'));
        }
    });

    // ===== FIELD VALIDATION =====

    function validateField(field) {
        removeErrorMessage(field);

        if (!field.value.trim()) {
            field.classList.add('error');
            showErrorMessage(field, field.title || 'This field is required');
            return false;
        }

        if (field.type === 'email') {
            const emailPattern = /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i;
            if (!emailPattern.test(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid email address');
                return false;
            }
        }

        if (field.type === 'tel') {
            const phonePattern = /^[0-9]{10}$/;
            if (!phonePattern.test(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid 10-digit phone number');
                return false;
            }
        }

        if (field.type === 'url') {
            const urlPattern = /^https?:\/\/.+/i;
            if (!urlPattern.test(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid URL (http:// or https://)');
                return false;
            }
        }

        if (field.type === 'number' && field.value) {
            if (isNaN(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid number');
                return false;
            }
        }

        field.classList.remove('error');
        return true;
    }

    function showErrorMessage(field, message) {
        removeErrorMessage(field);
        const errorSpan = document.createElement('span');
        errorSpan.className = 'error-message';
        errorSpan.innerHTML = `<i class="fas fa-exclamation-circle"></i> ${message}`;
        field.parentElement.appendChild(errorSpan);
    }

    function removeErrorMessage(field) {
        const parent = field.parentElement;
        const existingError = parent.querySelector('.error-message');
        if (existingError) existingError.remove();
    }

    // Attach validation and input helpers to visible inputs only (skip hidden)
    const allInputs = document.querySelectorAll('input:not([type="hidden"])');
    allInputs.forEach(input => {
        input.addEventListener('input', function() {
            if (this.classList.contains('error')) validateField(this);
        });

        input.addEventListener('blur', function() {
            validateField(this);
        });

        if (input.type === 'tel') {
            input.addEventListener('keypress', function(e) {
                if (!/^\d$/.test(e.key)) e.preventDefault();
            });

            input.addEventListener('paste', function(e) {
                e.preventDefault();
                const pasted = (e.clipboardData || window.clipboardData).getData('text');
                const digits = pasted.replace(/\D/g, '').slice(0, 10);
                this.value = digits;
                validateField(this);
            });
        }
    });

    // ===== FORM SUBMISSION =====
    const form = document.getElementById('detailsForm');
    const submitBtn = document.getElementById('submitBtn');

    if (form) {
        form.addEventListener('submit', function(e) {
            // Validate only visible required inputs (skip hidden inputs)
            const requiredInputs = this.querySelectorAll('input[required]:not([type="hidden"])');
            let isValid = true;
            let firstInvalid = null;

            requiredInputs.forEach(input => {
                if (!validateField(input)) {
                    isValid = false;
                    if (!firstInvalid) firstInvalid = input;
                }
            });

            if (!isValid) {
                e.preventDefault();
                if (firstInvalid) {
                    firstInvalid.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    firstInvalid.focus();
                }

                const errorSummary = document.createElement('div');
                errorSummary.className = 'error-summary';
                errorSummary.innerHTML = `<i class="fas fa-exclamation-circle"></i> Please fill all fields correctly`;

                const existingSummary = document.querySelector('.error-summary');
                if (existingSummary) existingSummary.remove();

                form.prepend(errorSummary);

                setTimeout(() => {
                    if (errorSummary && errorSummary.parentNode) errorSummary.remove();
                }, 3000);

                return false;
            }

            // Show loading state visually — button is NOT disabled before submit
            // so its name="generate" value is still included in POST data.
            // The <input type="hidden" name="generate"> in the HTML is also a safety net.
            if (submitBtn) {
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Generating...';
                // Use pointer-events:none instead of disabled to keep button out of POST
                submitBtn.style.pointerEvents = 'none';
                submitBtn.style.opacity = '0.7';
            }

            return true;
        });
    }

    // Focus first visible input on load
    const firstInput = document.querySelector('input:not([type="hidden"])');
    if (firstInput) firstInput.focus();

    // Reset button if user navigates back (bfcache)
    window.addEventListener('pageshow', function() {
        if (submitBtn) {
            submitBtn.innerHTML = '<i class="fas fa-file-export"></i> <span>Generate Document</span> <i class="fas fa-arrow-right"></i>';
            submitBtn.style.pointerEvents = '';
            submitBtn.style.opacity = '';
        }
    });
});