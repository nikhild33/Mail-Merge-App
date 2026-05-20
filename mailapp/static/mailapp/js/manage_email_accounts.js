// manage_email_accounts.js - Separate JavaScript file for Email Accounts Management

// Get CSRF token from window object (set in HTML)
const CSRF_TOKEN = window.CSRF_TOKEN || '';

// Function to show test email form for a specific account
function showTest(id) {
    // Hide all test rows first
    document.querySelectorAll('[id^="test-"]').forEach(row => {
        row.style.display = 'none';
    });
    
    // Show the selected test row
    const testRow = document.getElementById('test-' + id);
    if (testRow) {
        testRow.style.display = '';
        const testInput = testRow.querySelector('input');
        if (testInput) {
            testInput.focus();
        }
    }
}

// Function to hide test email form
function hideTest(id) {
    const testRow = document.getElementById('test-' + id);
    if (testRow) {
        testRow.style.display = 'none';
    }
}

// Function to toggle account active status via AJAX
function toggleAccount(id, btn) {
    fetch(`/email-accounts/${id}/toggle/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': CSRF_TOKEN,
            'X-Requested-With': 'XMLHttpRequest',
            'Content-Type': 'application/json'
        },
    })
    .then(response => response.json())
    .then(data => {
        const pill = document.getElementById('status-' + id);
        if (data.is_active) {
            // Update status pill
            pill.className = 'status-pill active';
            pill.innerHTML = '<span class="status-dot"></span> Active';
            
            // Update button styling
            btn.className = 'icon-btn toggle-on';
            btn.title = 'Deactivate';
            btn.querySelector('i').className = 'fas fa-toggle-on';
        } else {
            // Update status pill
            pill.className = 'status-pill inactive';
            pill.innerHTML = '<span class="status-dot"></span> Inactive';
            
            // Update button styling
            btn.className = 'icon-btn toggle-off';
            btn.title = 'Activate';
            btn.querySelector('i').className = 'fas fa-toggle-off';
        }
    })
    .catch(error => {
        console.error('Error toggling account:', error);
        // Optional: Show error message to user
        showTemporaryMessage('Failed to update account status', 'error');
    });
}

// Helper function to show temporary messages (optional)
function showTemporaryMessage(message, type) {
    const messagesContainer = document.querySelector('.manage-wrapper');
    if (!messagesContainer) return;
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type === 'error' ? 'error' : 'success'}`;
    alertDiv.innerHTML = `
        <i class="fas ${type === 'error' ? 'fa-exclamation-circle' : 'fa-check-circle'}"></i>
        ${message}
    `;
    
    // Insert at the top of the content area
    const pageHeader = document.querySelector('.page-header');
    if (pageHeader) {
        pageHeader.insertAdjacentElement('afterend', alertDiv);
    } else {
        messagesContainer.insertBefore(alertDiv, messagesContainer.firstChild);
    }
    
    // Auto-remove after 3 seconds
    setTimeout(() => {
        alertDiv.style.opacity = '0';
        alertDiv.style.transform = 'translateX(-10px)';
        alertDiv.style.transition = 'all 0.3s ease';
        setTimeout(() => {
            if (alertDiv.parentNode) alertDiv.remove();
        }, 300);
    }, 3000);
}

// Auto-dismiss flash messages after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
        setTimeout(() => {
            if (message && message.parentNode) {
                message.style.opacity = '0';
                message.style.transform = 'translateX(-10px)';
                message.style.transition = 'all 0.3s ease';
                setTimeout(() => {
                    if (message.parentNode) message.remove();
                }, 300);
            }
        }, 5000);
    });
    
    // Add keyboard shortcut to close test rows (Escape key)
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            const visibleTestRows = document.querySelectorAll('.test-row[style*="display: block"], .test-row[style*="display: "]');
            visibleTestRows.forEach(row => {
                if (row.style.display !== 'none') {
                    row.style.display = 'none';
                }
            });
        }
    });
});

// Make functions globally available for inline onclick handlers
window.showTest = showTest;
window.hideTest = hideTest;
window.toggleAccount = toggleAccount;