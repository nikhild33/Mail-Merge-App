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
            const originalName = nameElement.getAttribute('data-original') || nameElement.textContent;
            card.dataset.fieldNameOriginal = originalName.toLowerCase();
            card.dataset.fieldName = nameElement.textContent.toLowerCase();
        }
    });
    
    // ===== REAL-TIME FILTER FUNCTIONALITY =====
    const filterInput = document.getElementById('fieldSearch');
    const fieldsList = document.getElementById('fieldsList');
    const searchResult = document.getElementById('searchResult');
    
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
                    <p>No field named "${filterInput.value}"</p>
                `;
                fieldsList.appendChild(noResultsMessage);
            }
        } else {
            if (noResultsMessage) {
                noResultsMessage.remove();
                noResultsMessage = null;
            }
        }
        
        // Clear search result area
        if (searchResult) {
            searchResult.innerHTML = '';
        }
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
    
    // ===== FORM VALIDATION =====
    const addForms = document.querySelectorAll('.add-preset-form');
    addForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const input = this.querySelector('input[name="preset_value"]');
            if (input && !input.value.trim()) {
                e.preventDefault();
                input.classList.add('error');
                
                const errorMsg = document.createElement('div');
                errorMsg.className = 'error-message';
                errorMsg.textContent = 'Please enter a preset value';
                
                const existingError = this.querySelector('.error-message');
                if (existingError) existingError.remove();
                
                this.appendChild(errorMsg);
                
                input.addEventListener('input', function() {
                    this.classList.remove('error');
                    const error = this.closest('form')?.querySelector('.error-message');
                    if (error) error.remove();
                }, { once: true });
            }
        });
    });
    
    // Add styles
    const style = document.createElement('style');
    style.textContent = `
        .form-input.error {
            border-color: #dc2626 !important;
            background-color: #fef2f2 !important;
        }
        .error-message {
            color: #dc2626;
            font-size: 12px;
            margin-top: 5px;
            display: flex;
            align-items: center;
            gap: 4px;
        }
        .error-message::before {
            content: '⚠️';
            font-size: 12px;
        }
        .no-results {
            text-align: center;
            padding: 40px 20px;
            color: #8A9AA8;
            background: #f9fafc;
            border-radius: 16px;
            border: 2px dashed #B0C0CC;
            margin: 20px 0;
        }
        .no-results i {
            font-size: 40px;
            opacity: 0.5;
            margin-bottom: 10px;
        }
        .no-results p {
            color: #6b7a88;
            font-size: 15px;
        }
    `;
    document.head.appendChild(style);
});