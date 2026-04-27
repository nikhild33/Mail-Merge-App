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

    // ===== OPTIONAL FORMAT VALIDATION =====
    // Fields are all optional — only validate format when the user
    // has actually typed something into a typed field.

    function validateFormat(field) {
        removeErrorMessage(field);

        // Empty optional fields are always fine
        if (!field.value.trim()) {
            field.classList.remove('error');
            return true;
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
        const existing = parent.querySelector('.error-message');
        if (existing) existing.remove();
    }

    // Attach live format validation (only fires when field has content)
    const allInputs = document.querySelectorAll('input:not([type="hidden"])');
    allInputs.forEach(input => {
        input.addEventListener('input', function() {
            if (this.classList.contains('error')) validateFormat(this);
        });

        input.addEventListener('blur', function() {
            validateFormat(this);
        });

        // Tel: digits only
        if (input.type === 'tel') {
            input.addEventListener('keypress', function(e) {
                if (!/^\d$/.test(e.key)) e.preventDefault();
            });
            input.addEventListener('paste', function(e) {
                e.preventDefault();
                const pasted = (e.clipboardData || window.clipboardData).getData('text');
                const digits = pasted.replace(/\D/g, '').slice(0, 10);
                this.value = digits;
                validateFormat(this);
            });
        }
    });

    // ===== FORM SUBMISSION =====
    const form = document.getElementById('detailsForm');
    const submitBtn = document.getElementById('submitBtn');

    if (form) {
        form.addEventListener('submit', function(e) {
            // Only block submission if a filled field has a format error
            const filledInputs = Array.from(
                this.querySelectorAll('input:not([type="hidden"])')
            ).filter(inp => inp.value.trim() !== '');

            let isValid = true;
            let firstInvalid = null;

            filledInputs.forEach(input => {
                if (!validateFormat(input)) {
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
                return false;
            }

            // Show loading state
            if (submitBtn) {
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Generating...';
                submitBtn.style.pointerEvents = 'none';
                submitBtn.style.opacity = '0.7';
            }

            return true;
        });
    }

    // Focus first visible input on load
    const firstInput = document.querySelector('input:not([type="hidden"])');
    if (firstInput) firstInput.focus();

    // Reset button on back-navigation (bfcache)
    window.addEventListener('pageshow', function() {
        if (submitBtn) {
            submitBtn.innerHTML = '<i class="fas fa-file-export"></i> <span>Generate Document</span> <i class="fas fa-arrow-right"></i>';
            submitBtn.style.pointerEvents = '';
            submitBtn.style.opacity = '';
        }
    });
});