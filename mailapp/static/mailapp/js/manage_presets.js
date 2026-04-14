// manage_presets.js - Real-time filter functionality with formatted field names

document.addEventListener('DOMContentLoaded', function() {
    
    // ===== FORMAT FIELD NAMES =====
    function formatFieldName(name) {
        if (!name) return '';
        
        // Replace underscores with spaces
        let formatted = name.replace(/_/g, ' ');
        
        // Capitalize first letter of each word
        formatted = formatted.split(' ').map(word => {
            if (word.length === 0) return word;
            return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
        }).join(' ');
        
        return formatted;
    }
    
    // Apply formatting to all field name elements
    const fieldNameElements = document.querySelectorAll('.field-title h3');
    fieldNameElements.forEach(element => {
        const originalName = element.textContent;
        element.textContent = formatFieldName(originalName);
        element.setAttribute('data-original', originalName); // Store original if needed
    });
    
    // Update data-field-name attributes for search
    const fieldCards = document.querySelectorAll('.field-card');
    fieldCards.forEach(card => {
        const nameElement = card.querySelector('.field-title h3');
        if (nameElement) {
            // Store both original and formatted for search
            const originalName = card.getAttribute('data-field-original') || nameElement.getAttribute('data-original') || nameElement.textContent;
            card.dataset.fieldNameOriginal = originalName.toLowerCase();
            card.dataset.fieldName = nameElement.textContent.toLowerCase();
        }
    });
    
    // ===== REAL-TIME FILTER FUNCTIONALITY =====
    const filterInput = document.getElementById('fieldSearch');
    const fieldsList = document.getElementById('fieldsList');
    const searchResult = document.getElementById('searchResult');
    const searchBtn = document.getElementById('searchBtn');
    
    let noResultsMessage = null;
    
    function filterFields() {
        const filterText = filterInput.value.trim().toLowerCase();
        let visibleCount = 0;
        
        // Filter each field card
        fieldCards.forEach(card => {
            // Search in both original and formatted names
            const fieldNameOriginal = card.dataset.fieldNameOriginal || '';
            const fieldNameFormatted = card.dataset.fieldName || '';
            
            if (fieldNameOriginal.includes(filterText) || 
                fieldNameFormatted.includes(filterText) || 
                filterText === '') {
                card.style.display = 'block';
                visibleCount++;
            } else {
                card.style.display = 'none';
            }
        });
        
        // Show no results message if needed
        if (visibleCount === 0 && fieldCards.length > 0 && filterText !== '') {
            if (!noResultsMessage) {
                noResultsMessage = document.createElement('div');
                noResultsMessage.className = 'no-results';
                noResultsMessage.innerHTML = `
                    <i class="fas fa-search"></i>
                    <p>No field named "${escapeHtml(filterInput.value)}"</p>
                `;
                fieldsList.appendChild(noResultsMessage);
            }
        } else {
            if (noResultsMessage) {
                noResultsMessage.remove();
                noResultsMessage = null;
            }
        }
        
        // Update search result info
        if (searchResult) {
            if (filterText !== '' && visibleCount > 0) {
                searchResult.innerHTML = `<i class="fas fa-check-circle"></i> Found ${visibleCount} field${visibleCount !== 1 ? 's' : ''} matching "${escapeHtml(filterText)}".`;
                searchResult.style.color = '#7E6B56';
            } else if (filterText === '') {
                searchResult.innerHTML = '';
            }
        }
    }
    
    function escapeHtml(str) {
        if (!str) return '';
        return str.replace(/[&<>]/g, function(m) {
            if (m === '&') return '&amp;';
            if (m === '<') return '&lt;';
            if (m === '>') return '&gt;';
            return m;
        });
    }
    
    // Search button click
    if (searchBtn) {
        searchBtn.addEventListener('click', function(e) {
            e.preventDefault();
            filterFields();
            
            // Highlight matched fields
            const filterText = filterInput.value.trim().toLowerCase();
            if (filterText !== '') {
                fieldCards.forEach(card => {
                    const fieldNameOriginal = card.dataset.fieldNameOriginal || '';
                    const fieldNameFormatted = card.dataset.fieldName || '';
                    
                    if (fieldNameOriginal.includes(filterText) || fieldNameFormatted.includes(filterText)) {
                        card.classList.add('highlight');
                        setTimeout(() => {
                            card.classList.remove('highlight');
                        }, 1000);
                    }
                });
            }
        });
    }
    
    // Filter on input (as user types)
    if (filterInput) {
        filterInput.addEventListener('input', filterFields);
        
        // Clear filter on Escape key
        filterInput.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                this.value = '';
                filterFields();
            }
        });
        
        // Enter key triggers search
        filterInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                if (searchBtn) {
                    searchBtn.click();
                } else {
                    filterFields();
                }
            }
        });
    }
    
    // ===== AUTO-DISMISS MESSAGES =====
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
        setTimeout(() => {
            if (message) {
                message.style.transition = 'opacity 0.3s ease';
                message.style.opacity = '0';
                setTimeout(() => {
                    if (message.parentNode) {
                        message.remove();
                    }
                }, 300);
            }
        }, 5000);
    });
    
    // ===== ADD PRESET FORM VALIDATION =====
    const addForms = document.querySelectorAll('.add-preset-form');
    addForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const input = this.querySelector('input[name="preset_value"]');
            if (input && !input.value.trim()) {
                e.preventDefault();
                input.classList.add('error');
                
                // Remove existing error message
                const existingError = this.querySelector('.error-message');
                if (existingError) existingError.remove();
                
                // Add error message
                const errorMsg = document.createElement('div');
                errorMsg.className = 'error-message';
                errorMsg.textContent = 'Please enter a preset value';
                this.appendChild(errorMsg);
                
                // Remove error on input
                const removeError = function() {
                    input.classList.remove('error');
                    const error = input.closest('form')?.querySelector('.error-message');
                    if (error) error.remove();
                    input.removeEventListener('input', removeError);
                };
                input.addEventListener('input', removeError);
            } else if (input && input.value.trim()) {
                // Add loading state to button
                const submitBtn = this.querySelector('.btn-add');
                if (submitBtn) {
                    submitBtn.classList.add('loading');
                    submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Adding...';
                    submitBtn.disabled = true;
                }
            }
        });
    });
    
    // ===== CLEAR SEARCH ON INPUT CLEAR =====
    if (filterInput) {
        filterInput.addEventListener('input', function() {
            if (this.value === '') {
                filterFields();
            }
        });
    }
});