// select_temp.js - Clean version without duplicate counter

document.addEventListener('DOMContentLoaded', function() {
    // Get all DOM elements
    const checkboxes = document.querySelectorAll('.template-checkbox');
    const selectAll = document.getElementById('selectAll');
    const clearAll = document.getElementById('clearAll');
    const searchInput = document.getElementById('searchTemplates');
    const templateItems = document.querySelectorAll('.template-item');
    const selectedCountText = document.getElementById('selectedCountText');
    const totalCountSpan = document.getElementById('totalCount');
    const templatesList = document.getElementById('templatesList');
    const submitBtn = document.getElementById('submitBtn');
    const templateForm = document.getElementById('templateForm');

    // Initialize total count if element exists
    if (totalCountSpan && templateItems.length > 0) {
        totalCountSpan.textContent = templateItems.length + ' templates';
    }

    // Function to update selected count
    function updateSelectedCount() {
        // Get all checked checkboxes
        const checked = document.querySelectorAll('.template-checkbox:checked');
        const count = checked.length;
        const total = templateItems.length;

        // Update selected count display (only one place)
        if (selectedCountText) {
            selectedCountText.textContent = count + ' template' + (count !== 1 ? 's' : '') + ' selected';
        }

        // Update select all checkbox state
        if (selectAll) {
            selectAll.checked = count === total && total > 0;
            selectAll.indeterminate = count > 0 && count < total;
        }

        // Highlight selected items
        templateItems.forEach(item => {
            const checkbox = item.querySelector('.template-checkbox');
            if (checkbox && checkbox.checked) {
                item.classList.add('selected');
            } else {
                item.classList.remove('selected');
            }
        });

        // Enable/disable submit button based on selection
        if (submitBtn) {
            if (count > 0) {
                submitBtn.removeAttribute('disabled');
                submitBtn.classList.remove('disabled');
            } else {
                submitBtn.setAttribute('disabled', 'disabled');
                submitBtn.classList.add('disabled');
            }
        }
    }

    // Select All functionality
    if (selectAll) {
        selectAll.addEventListener('change', function(e) {
            const isChecked = e.target.checked;
            checkboxes.forEach(cb => {
                if (cb) cb.checked = isChecked;
            });
            updateSelectedCount();
        });
    }

    // Clear All button
    if (clearAll) {
        clearAll.addEventListener('click', function() {
            checkboxes.forEach(cb => {
                if (cb) cb.checked = false;
            });
            if (selectAll) selectAll.checked = false;
            updateSelectedCount();
        });
    }

    // Individual checkbox change
    checkboxes.forEach(cb => {
        if (cb) {
            cb.addEventListener('change', updateSelectedCount);
        }
    });

    // Search functionality
    if (searchInput && templateItems.length > 0) {
        searchInput.addEventListener('input', function(e) {
            const searchTerm = e.target.value.toLowerCase().trim();
            let visibleCount = 0;

            templateItems.forEach(item => {
                const name = item.dataset.name || '';
                if (name.includes(searchTerm) || searchTerm === '') {
                    item.style.display = 'block';
                    visibleCount++;
                } else {
                    item.style.display = 'none';
                }
            });

            // Handle no results message
            const existingNoResults = document.getElementById('noResults');
            
            if (visibleCount === 0 && templateItems.length > 0 && searchTerm !== '') {
                if (!existingNoResults && templatesList) {
                    const noResults = document.createElement('div');
                    noResults.id = 'noResults';
                    noResults.className = 'no-results';
                    noResults.innerHTML = '<i class="fas fa-search"></i><p>No templates match "' + escapeHtml(searchTerm) + '"</p>';
                    templatesList.appendChild(noResults);
                }
            } else {
                if (existingNoResults) {
                    existingNoResults.remove();
                }
            }

            // Update visible count in total count span
            if (totalCountSpan) {
                totalCountSpan.textContent = visibleCount + ' template' + (visibleCount !== 1 ? 's' : '');
            }
            
            // Reset select all when search results change
            if (selectAll) {
                selectAll.checked = false;
                selectAll.indeterminate = false;
            }
        });
    }
    
    // Escape HTML helper
    function escapeHtml(str) {
        if (!str) return '';
        return str.replace(/[&<>]/g, function(m) {
            if (m === '&') return '&amp;';
            if (m === '<') return '&lt;';
            if (m === '>') return '&gt;';
            return m;
        });
    }

    // Form submission validation
    if (templateForm) {
        templateForm.addEventListener('submit', function(e) {
            const checked = document.querySelectorAll('.template-checkbox:checked');
            if (checked.length === 0) {
                e.preventDefault();
                // Show tooltip instead of alert for better UX
                const bottomBar = document.querySelector('.bottom-bar');
                if (bottomBar) {
                    const existingTooltip = document.querySelector('.error-tooltip');
                    if (existingTooltip) existingTooltip.remove();
                    
                    const errorMsg = document.createElement('div');
                    errorMsg.className = 'error-tooltip';
                    errorMsg.textContent = 'Please select at least one template';
                    bottomBar.style.position = 'relative';
                    bottomBar.appendChild(errorMsg);
                    setTimeout(() => errorMsg.remove(), 2000);
                } else {
                    alert('Please select at least one template to load fields.');
                }
            } else {
                // Show loading state
                if (submitBtn) {
                    submitBtn.classList.add('loading');
                    submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Loading...';
                    submitBtn.disabled = true;
                }
            }
        });
    }

    // Click on template item to toggle checkbox
    templateItems.forEach(item => {
        item.addEventListener('click', function(e) {
            // Don't toggle if clicking directly on checkbox
            if (e.target.type !== 'checkbox') {
                const checkbox = this.querySelector('.template-checkbox');
                if (checkbox) {
                    checkbox.checked = !checkbox.checked;
                    updateSelectedCount();
                }
            }
        });
    });
    
    // Reset button when user navigates back (bfcache restores loading state)
    window.addEventListener('pageshow', function(e) {
        const btn = document.getElementById('submitBtn');
        if (btn) {
            btn.classList.remove('loading');
            btn.disabled = false;
            btn.innerHTML = '<span>Load Fields</span><i class="fas fa-arrow-right"></i>';
        }
    });

    // Initialize on page load
    updateSelectedCount();
});