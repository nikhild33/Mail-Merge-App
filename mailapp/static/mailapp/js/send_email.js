// send_email.js - Separate JavaScript file for Send Email page

document.addEventListener('DOMContentLoaded', function() {
    
    // ===== FROM EMAIL SELECT HANDLER =====
    const fromSelect = document.getElementById('from_email');
    const accountIdInput = document.getElementById('account_id');
    const sendBtn = document.getElementById('sendBtn');
    const emailForm = document.getElementById('emailForm');
    
    // Update account_id when from_email selection changes
    if (fromSelect && accountIdInput) {
        fromSelect.addEventListener('change', function() {
            const selectedOption = this.options[this.selectedIndex];
            const accountId = selectedOption.getAttribute('data-account-id');
            accountIdInput.value = accountId;
        });
    }
    
    // Initialize account_id on page load
    if (fromSelect && fromSelect.selectedIndex >= 0 && accountIdInput) {
        const selectedOption = fromSelect.options[fromSelect.selectedIndex];
        const accountId = selectedOption.getAttribute('data-account-id');
        if (accountId) {
            accountIdInput.value = accountId;
        }
    }
    
    // ===== FORM SUBMISSION HANDLER =====
    if (emailForm && sendBtn) {
        emailForm.addEventListener('submit', function(e) {
            // Validate required fields
            const toEmail = this.querySelector('input[name="to_email"]');
            const subject = this.querySelector('input[name="subject"]');
            const body = this.querySelector('textarea[name="body"]');
            const fromSelect = this.querySelector('select[name="from_email"]');
            
            let isValid = true;
            let errorMessage = '';
            
            if (!fromSelect || !fromSelect.value) {
                isValid = false;
                errorMessage = 'Please select a sender email account.';
            } else if (!toEmail || !toEmail.value.trim()) {
                isValid = false;
                errorMessage = 'Please enter a recipient email address.';
                toEmail.classList.add('error');
            } else if (!subject || !subject.value.trim()) {
                isValid = false;
                errorMessage = 'Please enter a subject.';
                subject.classList.add('error');
            } else if (!body || !body.value.trim()) {
                isValid = false;
                errorMessage = 'Please enter a message body.';
                body.classList.add('error');
            }
            
            // Remove error class on input
            const removeError = function() {
                this.classList.remove('error');
            };
            
            if (toEmail) toEmail.addEventListener('input', removeError);
            if (subject) subject.addEventListener('input', removeError);
            if (body) body.addEventListener('input', removeError);
            
            if (!isValid) {
                e.preventDefault();
                // Show error tooltip or alert
                const existingError = document.querySelector('.form-error-tooltip');
                if (existingError) existingError.remove();
                
                const errorDiv = document.createElement('div');
                errorDiv.className = 'form-error-tooltip';
                errorDiv.innerHTML = `<i class="fas fa-exclamation-circle"></i> ${errorMessage}`;
                errorDiv.style.cssText = `
                    background: #c05a4a;
                    color: white;
                    padding: 10px 15px;
                    border-radius: 10px;
                    font-size: 13px;
                    margin-bottom: 16px;
                    display: flex;
                    align-items: center;
                    gap: 8px;
                `;
                
                const pageHeader = document.querySelector('.page-header');
                if (pageHeader) {
                    pageHeader.insertAdjacentElement('afterend', errorDiv);
                    setTimeout(() => errorDiv.remove(), 3000);
                }
                return false;
            }
            
            // Show loading state
            sendBtn.classList.add('loading');
            sendBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Sending...';
            sendBtn.disabled = true;
        });
    }
    
    // ===== AUTO-DISMISS MESSAGES =====
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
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
    
    // ===== RESET BUTTON ON PAGE SHOW (bfcache) =====
    window.addEventListener('pageshow', function() {
        if (sendBtn) {
            sendBtn.classList.remove('loading');
            sendBtn.disabled = false;
            sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Send Email';
        }
    });
    
    // ===== ADD ERROR STYLES =====
    const style = document.createElement('style');
    style.textContent = `
        .form-group input.error,
        .form-group textarea.error,
        .form-group select.error {
            border-color: #c05a4a !important;
            background: rgba(192, 90, 74, 0.05) !important;
        }
        .form-error-tooltip {
            animation: slideInRight 0.3s ease;
        }
        @keyframes slideInRight {
            from {
                opacity: 0;
                transform: translateX(-15px);
            }
            to {
                opacity: 1;
                transform: translateX(0);
            }
        }
    `;
    document.head.appendChild(style);
});