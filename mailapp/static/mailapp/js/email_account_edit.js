// email_account_edit.js - Separate JavaScript file for Edit Email Account page

document.addEventListener('DOMContentLoaded', function() {
    
    // Get DOM elements
    const badges = document.querySelectorAll('.badge');
    const providerSelect = document.getElementById('providerSelect');
    const smtpHostInput = document.getElementById('smtpHost');
    const smtpPortInput = document.getElementById('smtpPort');
    const editForm = document.getElementById('editEmailAccountForm');
    const saveBtn = document.getElementById('saveBtn');
    const deleteForm = document.getElementById('deleteAccountForm');
    
    // Badge click → fill host + port
    if (badges.length > 0) {
        badges.forEach(badge => {
            badge.addEventListener('click', function() {
                const host = this.dataset.host;
                const port = this.dataset.port;
                
                if (host && smtpHostInput) {
                    smtpHostInput.value = host;
                }
                if (port && smtpPortInput) {
                    smtpPortInput.value = port;
                }
            });
        });
    }
    
    // Provider change → auto-fill host/port
    if (providerSelect) {
        providerSelect.addEventListener('change', function() {
            const defaults = {
                gmail:   { host: 'smtp.gmail.com',        port: 587 },
                outlook: { host: 'smtp-mail.outlook.com', port: 587 },
                custom:  { host: '',                       port: 587 },
            };
            const d = defaults[this.value] || defaults.custom;
            
            if (d.host !== undefined && smtpHostInput) {
                smtpHostInput.value = d.host;
            }
            if (smtpPortInput) {
                smtpPortInput.value = d.port;
            }
        });
    }
    
    // Form submission loading state for edit form
    if (editForm && saveBtn) {
        editForm.addEventListener('submit', function() {
            const originalHtml = saveBtn.innerHTML;
            saveBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Saving...';
            saveBtn.disabled = true;
            saveBtn.dataset.originalHtml = originalHtml;
        });
    }
    
    // Delete form confirmation is already handled by onsubmit attribute
    // This ensures the confirm dialog works as expected
    if (deleteForm) {
        // The onsubmit attribute already handles confirmation
        // No need to add another listener
    }
    
    // Auto-dismiss success/error messages after 5 seconds
    const alertMessages = document.querySelectorAll('.alert-success, .alert-error');
    if (alertMessages.length > 0) {
        alertMessages.forEach(message => {
            setTimeout(() => {
                message.style.transition = 'opacity 0.3s ease';
                message.style.opacity = '0';
                setTimeout(() => {
                    if (message.parentNode) {
                        message.remove();
                    }
                }, 300);
            }, 5000);
        });
    }
    
    // Add focus effects for better UX
    const formInputs = document.querySelectorAll('.form-group input, .form-group select');
    formInputs.forEach(input => {
        input.addEventListener('focus', function() {
            this.parentElement.classList.add('focused');
        });
        
        input.addEventListener('blur', function() {
            this.parentElement.classList.remove('focused');
        });
    });
    
    // Password field helper - show warning when typing
    const passwordInput = document.querySelector('input[name="password"]');
    if (passwordInput) {
        passwordInput.addEventListener('focus', function() {
            const hint = this.parentElement.querySelector('.hint');
            if (hint) {
                hint.style.color = 'var(--brown-primary)';
                hint.style.transition = 'color 0.2s';
            }
        });
        
        passwordInput.addEventListener('blur', function() {
            const hint = this.parentElement.querySelector('.hint');
            if (hint) {
                hint.style.color = '';
            }
        });
    }
});