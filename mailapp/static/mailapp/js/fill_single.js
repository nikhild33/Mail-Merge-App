// fill_single.js - Matching fill_details.js functionality

document.addEventListener('DOMContentLoaded', function() {
    
    // ===== COMBOBOX DROPDOWN FUNCTIONALITY =====
    const comboboxWrappers = document.querySelectorAll('.combobox-wrapper');
    const dropdownMenus = document.querySelectorAll('.dropdown-menu');
    const dropdownItems = document.querySelectorAll('.dropdown-item');
    
    // Toggle dropdown on arrow click
    comboboxWrappers.forEach(wrapper => {
        const input = wrapper.querySelector('.combobox-input');
        const arrow = wrapper.querySelector('.combobox-arrow');
        const fieldName = wrapper.dataset.field;
        const dropdown = document.getElementById(`dropdown-${fieldName}`);
        
        if (arrow && dropdown) {
            arrow.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                
                // Close all other dropdowns
                dropdownMenus.forEach(menu => {
                    if (menu.id !== `dropdown-${fieldName}`) {
                        menu.classList.remove('show');
                    }
                });
                
                // Toggle current dropdown
                dropdown.classList.toggle('show');
            });
            
            // Close dropdown when clicking outside
            document.addEventListener('click', function(event) {
                if (!event.target.closest('.combobox-wrapper')) {
                    dropdown.classList.remove('show');
                }
            });
        }
    });
    
    // Select preset value
    dropdownItems.forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            
            const value = this.dataset.value;
            const dropdown = this.closest('.dropdown-menu');
            
            if (dropdown) {
                const fieldName = dropdown.dataset.field;
                const input = document.getElementById(`${fieldName}_input`);
                
                if (input) {
                    input.value = value;
                    dropdown.classList.remove('show');
                    validateField(input);
                    
                    // Trigger input event for any listeners
                    input.dispatchEvent(new Event('input'));
                }
            }
        });
    });
    
    // Close dropdowns on Escape key
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            dropdownMenus.forEach(menu => {
                menu.classList.remove('show');
            });
        }
    });
    
    // ===== FIELD VALIDATION =====
    
    function validateField(field) {
        // Remove existing error message
        removeErrorMessage(field);
        
        if (!field.value.trim()) {
            field.classList.add('error');
            showErrorMessage(field, field.title || 'This field is required');
            return false;
        }
        
        // Email validation
        if (field.type === 'email') {
            const emailPattern = /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i;
            if (!emailPattern.test(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid email address');
                return false;
            }
        }
        
        // Phone validation
        if (field.type === 'tel') {
            const phonePattern = /^[0-9]{10}$/;
            if (!phonePattern.test(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid 10-digit phone number');
                return false;
            }
        }
        
        // URL validation
        if (field.type === 'url') {
            const urlPattern = /^https?:\/\/.+/i;
            if (!urlPattern.test(field.value)) {
                field.classList.add('error');
                showErrorMessage(field, 'Please enter a valid URL (http:// or https://)');
                return false;
            }
        }
        
        // Number validation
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
    
    // Add validation listeners to all inputs
    const allInputs = document.querySelectorAll('input');
    allInputs.forEach(input => {
        input.addEventListener('input', function() {
            if (this.classList.contains('error')) {
                validateField(this);
            }
        });
        
        input.addEventListener('blur', function() {
            validateField(this);
        });
        
        // Phone input handling - only allow digits
        if (input.type === 'tel') {
            input.addEventListener('keypress', function(e) {
                if (!/^\d$/.test(e.key)) {
                    e.preventDefault();
                }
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
            const requiredInputs = this.querySelectorAll('input[required]');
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
                
                // Show error summary
                const errorSummary = document.createElement('div');
                errorSummary.className = 'error-summary';
                errorSummary.innerHTML = `
                    <i class="fas fa-exclamation-circle"></i>
                    Please fill all fields correctly
                `;
                
                const existingSummary = document.querySelector('.error-summary');
                if (existingSummary) existingSummary.remove();
                
                form.prepend(errorSummary);
                
                setTimeout(() => {
                    if (errorSummary && errorSummary.parentNode) errorSummary.remove();
                }, 3000);
                
                return false;
            }
            
            // Show loading state
            if (submitBtn) {
                submitBtn.classList.add('loading');
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Generating...';
                submitBtn.disabled = true;
            }
            
            return true;
        });
    }
    
    // Auto-focus first input on page load
    const firstInput = document.querySelector('input:not([type="hidden"])');
    if (firstInput) {
        firstInput.focus();
    }
});