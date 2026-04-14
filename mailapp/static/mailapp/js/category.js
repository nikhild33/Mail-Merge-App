// multi-merge.js - Separate JavaScript file for Multi Template Merge page

// Initialize all functionality when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    
    // Initialize Select2 if jQuery and Select2 are loaded
    if (typeof $ !== 'undefined' && $.fn && $.fn.select2) {
        $('#categorySelect').select2({
            placeholder: "Choose a category...",
            allowClear: false,
            width: '100%',
            theme: 'default'
        });
    }

    // Get form elements
    const form = document.getElementById('categoryForm');
    const submitBtn = document.getElementById('submitBtn');
    const categorySelect = document.getElementById('categorySelect');
    
    // Form submission with loading state and validation
    if (form && submitBtn && categorySelect) {
        form.addEventListener('submit', function(e) {
            // Check if category is selected
            if (!categorySelect.value) {
                e.preventDefault();
                // Highlight the select with error border
                if (typeof $ !== 'undefined' && $.fn && $.fn.select2) {
                    $('.select2-selection').css('border-color', '#c05a4a');
                    setTimeout(() => {
                        $('.select2-selection').css('border-color', '');
                    }, 2000);
                }
                return false;
            }
            
            // Show loading state
            submitBtn.classList.add('loading');
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Loading...';
            submitBtn.disabled = true;
        });
    }
    
    // Clear border highlight on select change
    if (typeof $ !== 'undefined' && $.fn && $.fn.select2 && categorySelect) {
        $('#categorySelect').on('change', function() {
            if (this.value) {
                $('.select2-selection').css('border-color', '');
            }
        });
    }
});

// Reset button when user navigates back (browser restores page from bfcache
// with the loading state still applied — this clears it)
window.addEventListener('pageshow', function(e) {
    const btn = document.getElementById('submitBtn');
    if (btn) {
        btn.classList.remove('loading');
        btn.disabled = false;
        btn.innerHTML = 'Continue <i class="fas fa-arrow-right"></i>';
    }
});

// Also handle when coming back via history.back()
window.addEventListener('popstate', function() {
    const btn = document.getElementById('submitBtn');
    if (btn) {
        btn.classList.remove('loading');
        btn.disabled = false;
        btn.innerHTML = 'Continue <i class="fas fa-arrow-right"></i>';
    }
});