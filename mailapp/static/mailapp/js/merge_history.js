// merge_history.js - Real-time filters for merge history

document.addEventListener('DOMContentLoaded', function() {
    
    // ===== REAL-TIME FILTERS =====
    const fileNameInput = document.getElementById('fileNameSearch');
    const fieldSelect = document.getElementById('fieldSelect');
    const valueInput = document.getElementById('valueInput');
    const tableBody = document.getElementById('tableBody');
    const noResultsMsg = document.getElementById('noSearchResults');
    const visibleCountSpan = document.getElementById('visibleCount');
    const filterResults = document.getElementById('filterResults');
    const clearFileName = document.getElementById('clearFileName');
    const clearValue = document.getElementById('clearValue');
    const clearAllBtn = document.getElementById('clearAllFilters');
    const applyBtn = document.getElementById('applyFilters');
    
    if (tableBody) {
        const fileRows = document.querySelectorAll('.file-row');
        const totalFiles = fileRows.length;
        
        // Update results count
        function updateResultsCount(visibleCount) {
            if (visibleCountSpan) {
                visibleCountSpan.textContent = visibleCount;
            }
            
            if (filterResults) {
                if (visibleCount === totalFiles) {
                    filterResults.textContent = 'Showing all files';
                    filterResults.className = 'filter-results';
                } else {
                    filterResults.textContent = `Showing ${visibleCount} of ${totalFiles} files`;
                    filterResults.className = 'filter-results active';
                }
            }
        }
        
        // Main filter function - only filters by filename in real-time
        function filterFiles() {
            const fileNameTerm = fileNameInput ? fileNameInput.value.trim().toLowerCase() : '';
            
            let visibleCount = 0;
            
            fileRows.forEach(row => {
                const fileName = row.dataset.filename || '';
                const templateName = row.dataset.template || '';
                
                // Only filter by filename in real-time
                let fileNameMatch = fileNameTerm === '' || 
                                   fileName.includes(fileNameTerm) || 
                                   templateName.includes(fileNameTerm);
                
                if (fileNameMatch) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
            });
            
            // Update results count
            updateResultsCount(visibleCount);
            
            // Show/hide no results message
            if (noResultsMsg) {
                if (visibleCount === 0 && totalFiles > 0 && fileNameTerm !== '') {
                    noResultsMsg.style.display = 'block';
                } else {
                    noResultsMsg.style.display = 'none';
                }
            }
            
            // Show/hide clear button
            if (clearFileName) {
                clearFileName.style.display = fileNameTerm ? 'flex' : 'none';
            }
        }
        
        // Function to apply all filters (including field/value) via URL
        function applyAllFilters() {
            const url = new URL(window.location.href);
            const params = new URLSearchParams(url.search);
            
            // Get current values
            const fileName = fileNameInput ? fileNameInput.value.trim() : '';
            const field = fieldSelect ? fieldSelect.value : '';
            const value = valueInput ? valueInput.value.trim() : '';
            
            // Update URL parameters
            if (fileName) {
                params.set('file_search', fileName);
            } else {
                params.delete('file_search');
            }
            
            if (field) {
                params.set('search_field', field);
            } else {
                params.delete('search_field');
            }
            
            if (value) {
                params.set('search_value', value);
            } else {
                params.delete('search_value');
            }
            
            // Keep template param if exists
            const templateParam = params.get('template');
            
            // Redirect to new URL
            let newUrl = window.location.pathname + '?' + params.toString();
            window.location.href = newUrl;
        }
        
        // Add event listeners for real-time filename filtering
        if (fileNameInput) {
            fileNameInput.addEventListener('input', filterFiles);
        }
        
        // For field and value, we need to trigger a page reload with filters
        if (fieldSelect) {
            fieldSelect.addEventListener('change', function() {
                // Only reload if there's a value selected or if value input has content
                if (this.value || (valueInput && valueInput.value.trim())) {
                    applyAllFilters();
                }
            });
        }
        
        if (valueInput) {
            // Add debounce to prevent too many reloads
            let valueTimeout;
            valueInput.addEventListener('input', function() {
                clearTimeout(valueTimeout);
                valueTimeout = setTimeout(() => {
                    // Only reload if field is selected or value has content
                    if (this.value.trim() || (fieldSelect && fieldSelect.value)) {
                        applyAllFilters();
                    }
                }, 500); // Wait 500ms after user stops typing
            });
        }
        
        // Clear individual filters
        if (clearFileName) {
            clearFileName.addEventListener('click', function() {
                if (fileNameInput) {
                    fileNameInput.value = '';
                    filterFiles();
                    fileNameInput.focus();
                    
                    // Also update URL to remove file_search
                    const url = new URL(window.location.href);
                    const params = new URLSearchParams(url.search);
                    params.delete('file_search');
                    
                    let newUrl = window.location.pathname + '?' + params.toString();
                    window.history.replaceState({}, '', newUrl);
                }
            });
        }
        
        if (clearValue) {
            clearValue.addEventListener('click', function() {
                if (valueInput) {
                    valueInput.value = '';
                    
                    // Update URL to remove search_value
                    const url = new URL(window.location.href);
                    const params = new URLSearchParams(url.search);
                    params.delete('search_value');
                    
                    let newUrl = window.location.pathname + '?' + params.toString();
                    window.location.href = newUrl;
                }
            });
        }
        
        // Clear all filters
        if (clearAllBtn) {
            clearAllBtn.addEventListener('click', function() {
                // Clear all inputs
                if (fileNameInput) fileNameInput.value = '';
                if (fieldSelect) fieldSelect.value = '';
                if (valueInput) valueInput.value = '';
                
                // Redirect to base URL (without filters)
                const baseUrl = window.location.pathname;
                const templateParam = new URLSearchParams(window.location.search).get('template');
                let newUrl = baseUrl;
                if (templateParam) {
                    newUrl += '?template=' + templateParam;
                }
                window.location.href = newUrl;
            });
        }
        
        // Keyboard shortcuts
        if (fileNameInput) {
            fileNameInput.addEventListener('keydown', function(e) {
                if (e.key === 'Escape') {
                    this.value = '';
                    filterFiles();
                    
                    // Update URL
                    const url = new URL(window.location.href);
                    const params = new URLSearchParams(url.search);
                    params.delete('file_search');
                    
                    let newUrl = window.location.pathname + '?' + params.toString();
                    window.history.replaceState({}, '', newUrl);
                }
            });
        }
        
        if (valueInput) {
            valueInput.addEventListener('keydown', function(e) {
                if (e.key === 'Enter' && (this.value.trim() || (fieldSelect && fieldSelect.value))) {
                    e.preventDefault();
                    applyAllFilters();
                }
                if (e.key === 'Escape') {
                    this.value = '';
                }
            });
        }
        
        // Initial filter (in case of pre-filled values)
        filterFiles();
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
    
    // ===== CONFIRM DELETE =====
    const deleteForms = document.querySelectorAll('.delete-form');
    deleteForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!confirm('Delete this document permanently?')) {
                e.preventDefault();
            }
        });
    });
});