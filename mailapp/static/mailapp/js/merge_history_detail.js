// merge_history_detail.js - Merge history detail functionality

document.addEventListener('DOMContentLoaded', function() {
    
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
            if (!confirm('Delete permanently?')) {
                e.preventDefault();
            }
        });
    });
    
    // ===== TOOLTIP FUNCTIONALITY (optional) =====
    const actionButtons = document.querySelectorAll('.action-icon, .action-btn');
    actionButtons.forEach(btn => {
        btn.addEventListener('mouseenter', function() {
            this.style.transition = 'all 0.2s ease';
        });
    });
});