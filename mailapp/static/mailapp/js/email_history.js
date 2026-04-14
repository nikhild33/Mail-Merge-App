// email_history.js - Separate JavaScript file for Email History page

$(document).ready(function() {
    // Template - WITH clear button
    $('#templateSelect').select2({
        placeholder: "Select template...",
        allowClear: true,
        width: '100%'
    });

    // From Email - WITH clear button (no search)
    $('#fromEmailSelect').select2({ 
        minimumResultsForSearch: Infinity,
        placeholder: "Select sender...",
        allowClear: true,
        width: '100%'
    });
    
    // To Email - WITH clear button (no search)
    $('#toEmailSelect').select2({ 
        minimumResultsForSearch: Infinity,
        placeholder: "Select recipient...",
        allowClear: true,
        width: '100%'
    });

    // User - WITH clear button (only for admin)
    if ($('#userSelect').length) {
        $('#userSelect').select2({
            placeholder: "Select user...",
            allowClear: true,
            width: '100%'
        });
    }

    // Handle filter changes
    const filterSelectors = '#templateSelect, #fromEmailSelect, #toEmailSelect';
    const userSelector = $('#userSelect').length ? ', #userSelect' : '';
    
    $(filterSelectors + userSelector).on('change', function() {
        const params = new URLSearchParams(window.location.search);
        
        const template = $('#templateSelect').val();
        const fromEmail = $('#fromEmailSelect').val();
        const toEmail = $('#toEmailSelect').val();
        const user = $('#userSelect').val();
        
        // Handle template filter
        if (template && template !== '') {
            params.set('template', template);
        } else {
            params.delete('template');
        }
        
        // Handle from email filter
        if (fromEmail && fromEmail !== '') {
            params.set('from_email', fromEmail);
        } else {
            params.delete('from_email');
        }
        
        // Handle to email filter
        if (toEmail && toEmail !== '') {
            params.set('to_email', toEmail);
        } else {
            params.delete('to_email');
        }
        
        // Handle user filter (admin only)
        if (user && user !== '') {
            params.set('user', user);
        } else {
            params.delete('user');
        }
        
        // Preserve sort parameters when changing filters
        const currentSortBy = params.get('sort_by');
        const currentSortOrder = params.get('sort_order');
        
        if (!currentSortBy && !currentSortOrder) {
            // Default to newest first if no sort specified
            params.set('sort_by', 'date');
            params.set('sort_order', 'desc');
        }
        
        window.location.search = params.toString();
    });

    // Sort buttons
    $('.sort-btn').click(function() {
        const params = new URLSearchParams(window.location.search);
        const order = $(this).data('order');
        
        params.set('sort_by', 'date');
        params.set('sort_order', order);
        
        // Preserve existing filters when sorting
        const template = $('#templateSelect').val();
        const fromEmail = $('#fromEmailSelect').val();
        const toEmail = $('#toEmailSelect').val();
        const user = $('#userSelect').val();
        
        if (template && template !== '') params.set('template', template);
        if (fromEmail && fromEmail !== '') params.set('from_email', fromEmail);
        if (toEmail && toEmail !== '') params.set('to_email', toEmail);
        if (user && user !== '') params.set('user', user);
        
        window.location.search = params.toString();
    });
    
    // Auto-dismiss any flash messages after 5 seconds
    const flashMessages = document.querySelectorAll('.alert-success, .alert-error, .alert-info');
    if (flashMessages.length > 0) {
        flashMessages.forEach(message => {
            setTimeout(() => {
                if (message && message.parentNode) {
                    message.style.transition = 'opacity 0.3s ease';
                    message.style.opacity = '0';
                    setTimeout(() => {
                        if (message.parentNode) message.remove();
                    }, 300);
                }
            }, 5000);
        });
    }
});