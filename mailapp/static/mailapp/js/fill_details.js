// fill_details.js - Complete functionality with working dropdown

document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('detailsForm');
    const submitBtn = document.getElementById('submitBtn');
    
    // ===== COMBOBOX FUNCTIONALITY =====
    const comboboxWrappers = document.querySelectorAll('.combobox-wrapper');
    
    console.log('Found combobox wrappers:', comboboxWrappers.length); // Debug
    
    comboboxWrappers.forEach(wrapper => {
        const input = wrapper.querySelector('.combobox-input');
        const arrow = wrapper.querySelector('.combobox-arrow');
        
        // Get presets from data-presets attribute
        const presetsString = input ? input.dataset.presets : '';
        console.log('Presets string:', presetsString); // Debug
        
        // Parse presets - handle both string and array
        let presets = [];
        if (presetsString) {
            if (presetsString.includes(',')) {
                presets = presetsString.split(',').map(p => p.trim());
            } else {
                presets = [presetsString];
            }
        }
        
        console.log('Parsed presets:', presets); // Debug
        
        if (input && arrow && presets.length > 0) {
            console.log('Setting up combobox for:', input.id);
            
            // Click on arrow to show dropdown
            arrow.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                console.log('Arrow clicked, showing dropdown with presets:', presets);
                showDropdown(input, presets);
            });
            
            // Click on input to show dropdown
            input.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                console.log('Input clicked, showing dropdown with presets:', presets);
                showDropdown(input, presets);
            });
            
            // Input event for filtering
            input.addEventListener('input', function(e) {
                e.preventDefault();
                e.stopPropagation();
                console.log('Input event, filtering dropdown');
                filterDropdown(input, presets);
                this.classList.remove('error');
            });
            
            // Focus event
            input.addEventListener('focus', function() {
                console.log('Input focused');
            });
            
            // Keydown for keyboard navigation
            input.addEventListener('keydown', function(e) {
                handleKeyboard(e, input, presets);
            });
            
            // Blur event
            input.addEventListener('blur', function() {
                // Delay to allow click on dropdown
                setTimeout(() => {
                    const dropdown = document.querySelector('.combobox-dropdown');
                    if (dropdown) {
                        const active = document.activeElement;
                        if (!dropdown.contains(active)) {
                            dropdown.remove();
                        }
                    }
                }, 200);
            });
        } else {
            console.log('Skipping combobox - missing elements or presets:', 
                {hasInput: !!input, hasArrow: !!arrow, presetsCount: presets.length});
        }
    });
    
    // ===== DROPDOWN FUNCTIONS =====
    
    function showDropdown(input, presets) {
        console.log('showDropdown called with presets:', presets);
        
        // Remove existing dropdown
        const existingDropdown = document.querySelector('.combobox-dropdown');
        if (existingDropdown) existingDropdown.remove();
        
        if (!presets || presets.length === 0) {
            console.log('No presets to show');
            return;
        }
        
        // Create dropdown
        const dropdown = document.createElement('div');
        dropdown.className = 'combobox-dropdown';
        
        // Position dropdown
        const rect = input.getBoundingClientRect();
        dropdown.style.top = (rect.bottom + window.scrollY + 5) + 'px';
        dropdown.style.left = (rect.left + window.scrollX) + 'px';
        dropdown.style.width = rect.width + 'px';
        
        console.log('Dropdown position:', {top: dropdown.style.top, left: dropdown.style.left, width: dropdown.style.width});
        
        // Add items
        presets.forEach(preset => {
            if (preset && preset.trim()) {
                const item = document.createElement('div');
                item.className = 'combobox-dropdown-item';
                item.textContent = preset.trim();
                item.dataset.value = preset.trim();
                
                item.addEventListener('click', function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('Item clicked:', this.dataset.value);
                    input.value = this.dataset.value;
                    dropdown.remove();
                    input.focus();
                    // Trigger validation
                    validateInput(input);
                });
                
                dropdown.appendChild(item);
            }
        });
        
        // Close on click outside
        setTimeout(() => {
            document.addEventListener('click', function closeDropdown(e) {
                if (!dropdown.contains(e.target) && e.target !== input && e.target !== arrow) {
                    console.log('Click outside, closing dropdown');
                    dropdown.remove();
                    document.removeEventListener('click', closeDropdown);
                }
            });
        }, 100);
        
        document.body.appendChild(dropdown);
        console.log('Dropdown appended to body');
    }
    
    function filterDropdown(input, presets) {
        const searchTerm = input.value.toLowerCase();
        const dropdown = document.querySelector('.combobox-dropdown');
        
        if (dropdown) {
            const items = dropdown.querySelectorAll('.combobox-dropdown-item');
            items.forEach(item => {
                const value = item.dataset.value.toLowerCase();
                if (value.includes(searchTerm) || searchTerm === '') {
                    item.style.display = 'block';
                } else {
                    item.style.display = 'none';
                }
            });
        } else {
            // If no dropdown, show one
            if (input.value.length > 0) {
                showDropdown(input, presets);
            }
        }
    }
    
    function handleKeyboard(e, input, presets) {
        const dropdown = document.querySelector('.combobox-dropdown');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            if (!dropdown) {
                showDropdown(input, presets);
            } else {
                // Focus first item
                const firstItem = dropdown.querySelector('.combobox-dropdown-item');
                if (firstItem) firstItem.focus();
            }
        }
        
        if (e.key === 'ArrowUp') {
            e.preventDefault();
            // Handle up arrow if needed
        }
        
        if (e.key === 'Escape') {
            const dropdown = document.querySelector('.combobox-dropdown');
            if (dropdown) dropdown.remove();
        }
        
        if (e.key === 'Enter') {
            const dropdown = document.querySelector('.combobox-dropdown');
            if (dropdown && dropdown.style.display !== 'none') {
                e.preventDefault();
                // Select first visible item
                const visibleItem = dropdown.querySelector('.combobox-dropdown-item[style*="display: block"], .combobox-dropdown-item:not([style*="display: none"])');
                if (visibleItem) {
                    input.value = visibleItem.dataset.value;
                    dropdown.remove();
                }
            }
        }
        
        if (e.key === 'Tab' && input.value.length > 0) {
            // Auto-complete on Tab
            const match = presets.find(preset => 
                preset.toLowerCase().startsWith(input.value.toLowerCase())
            );
            if (match && match !== input.value) {
                e.preventDefault();
                input.value = match;
            }
        }
    }
    
    // ===== FORM VALIDATION FUNCTIONS =====
    
    function validateInput(input) {
        const isValid = input.checkValidity();
        const value = input.value.trim();
        
        if (input.hasAttribute('required') && !value) {
            input.classList.add('error');
            showErrorMessage(input, 'This field is required');
            return false;
        } else if (input.type === 'email' && value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
            input.classList.add('error');
            showErrorMessage(input, 'Please enter a valid email address');
            return false;
        } else if (input.type === 'tel' && value && !/^\d{10}$/.test(value)) {
            input.classList.add('error');
            showErrorMessage(input, 'Please enter a valid 10-digit phone number');
            return false;
        } else if (input.type === 'url' && value && !/^https?:\/\/.+/.test(value)) {
            input.classList.add('error');
            showErrorMessage(input, 'Please enter a valid URL (http:// or https://)');
            return false;
        } else if (input.type === 'number' && value && isNaN(value)) {
            input.classList.add('error');
            showErrorMessage(input, 'Please enter a valid number');
            return false;
        } else if (input.pattern && value && !new RegExp(input.pattern).test(value)) {
            input.classList.add('error');
            showErrorMessage(input, input.title || 'Invalid format');
            return false;
        } else {
            input.classList.remove('error');
            removeErrorMessage(input);
            return true;
        }
    }
    
    function showErrorMessage(input, message) {
        removeErrorMessage(input);
        const errorSpan = document.createElement('span');
        errorSpan.className = 'error-message';
        errorSpan.innerHTML = `<i class="fas fa-exclamation-circle"></i> ${message}`;
        input.parentElement.appendChild(errorSpan);
    }
    
    function removeErrorMessage(input) {
        const parent = input.parentElement;
        const existingError = parent.querySelector('.error-message');
        if (existingError) existingError.remove();
    }
    
    // Real-time validation for all inputs
    if (form) {
        const allInputs = form.querySelectorAll('input:not([type="hidden"])');
        allInputs.forEach(input => {
            input.addEventListener('blur', () => validateInput(input));
            input.addEventListener('input', () => {
                if (input.classList.contains('error')) {
                    validateInput(input);
                }
            });
        });
        
        // Form submission validation
        form.addEventListener('submit', function(e) {
            let isValid = true;
            const requiredInputs = form.querySelectorAll('input[required]');
            
            requiredInputs.forEach(input => {
                if (!validateInput(input)) {
                    isValid = false;
                }
            });
            
            if (!isValid) {
                e.preventDefault();
                // Scroll to first error
                const firstError = form.querySelector('.error');
                if (firstError) {
                    firstError.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
                return false;
            }
            
            // Show loading state
            if (submitBtn) {
                submitBtn.classList.add('loading');
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Generating...';
                submitBtn.disabled = true;
            }
        });
    }
    
    // ===== CLOSE DROPDOWNS ON CLICK OUTSIDE =====
    document.addEventListener('click', function(e) {
        const dropdown = document.querySelector('.combobox-dropdown');
        if (dropdown) {
            if (!dropdown.contains(e.target) && !e.target.classList.contains('combobox-arrow') && !e.target.classList.contains('combobox-input')) {
                dropdown.remove();
            }
        }
    });
    
    // Auto-focus first input on page load
    if (form) {
        const firstInput = form.querySelector('input:not([type="hidden"])');
        if (firstInput) {
            firstInput.focus();
        }
    }
});