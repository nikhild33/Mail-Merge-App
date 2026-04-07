// email_account_add.js - Separate JavaScript file for Add Email Account page

document.addEventListener('DOMContentLoaded', function() {
    
    // Get DOM elements
    const badges = document.querySelectorAll('.badge');
    const providerSelect = document.getElementById('providerSelect');
    const smtpHostInput = document.getElementById('smtpHost');
    const smtpPortInput = document.getElementById('smtpPort');
    const form = document.getElementById('emailAccountForm');
    
    // Badge click → fill host + port
    if (badges.length > 0) {
        badges.forEach(badge => {
            badge.addEventListener('click', function() {
                const host = this.dataset.host;
                const port = this.dataset.port;
                
                if (host) {
                    smtpHostInput.value = host;
                }
                if (port) {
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
    
    // Optional: Add form submission loading state
    if (form) {
        form.addEventListener('submit', function() {
            const submitBtn = document.querySelector('.btn-save');
            if (submitBtn) {
                const originalHtml = submitBtn.innerHTML;
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Saving...';
                submitBtn.disabled = true;
                
                // Store original content to restore if needed (though form will submit)
                submitBtn.dataset.originalHtml = originalHtml;
            }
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
});