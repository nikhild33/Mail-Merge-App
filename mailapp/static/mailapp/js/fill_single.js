// fill_template.js - Matching fill_details.js functionality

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
        if (!field.value.trim()) {
            field.classList.add('error');
            return false;
        }
        
        // Email validation
        if (field.type === 'email') {
            const emailPattern = /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i;
            if (!emailPattern.test(field.value)) {
                field.classList.add('error');
                return false;
            }
        }
        
        // Phone validation
        if (field.type === 'tel') {
            const phonePattern = /^[0-9]{10}$/;
            if (!phonePattern.test(field.value)) {
                field.classList.add('error');
                return false;
            }
        }
        
        // URL validation
        if (field.type === 'url') {
            const urlPattern = /^https?:\/\/.+/i;
            if (!urlPattern.test(field.value)) {
                field.classList.add('error');
                return false;
            }
        }
        
        field.classList.remove('error');
        return true;
    }
    
    // Add validation listeners to all inputs
    const allInputs = document.querySelectorAll('input');
    allInputs.forEach(input => {
        input.addEventListener('input', function() {
            validateField(this);
        });
        
        input.addEventListener('blur', function() {
            validateField(this);
        });
        
        // Phone input handling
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
            });
        }
    });
    
    // ===== FORM SUBMISSION =====
    const form = document.getElementById('detailsForm');
    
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
                    if (errorSummary) errorSummary.remove();
                }, 3000);
            }
        });
    }
});