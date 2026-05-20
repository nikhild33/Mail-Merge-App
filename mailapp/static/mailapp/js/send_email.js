// send_email.js

document.addEventListener('DOMContentLoaded', function () {

    // ── Account selector → hidden account_id input ─────────────────────
    const fromSelect     = document.getElementById('from_email');
    const accountIdInput = document.getElementById('account_id');

    function syncAccountId() {
        const opt = fromSelect && fromSelect.options[fromSelect.selectedIndex];
        if (opt && accountIdInput) {
            accountIdInput.value = opt.getAttribute('data-account-id') || '';
        }
    }

    if (fromSelect) {
        fromSelect.addEventListener('change', syncAccountId);
        syncAccountId();
    }

    // ── AJAX form submission ────────────────────────────────────────────
    const emailForm = document.getElementById('emailForm');
    const sendBtn   = document.getElementById('sendBtn');

    if (emailForm && sendBtn) {
        emailForm.addEventListener('submit', async function (e) {
            e.preventDefault();

            // Client-side validation
            const toField      = emailForm.querySelector('input[name="to_email"]');
            const subjectField = emailForm.querySelector('input[name="subject"]');
            const bodyField    = emailForm.querySelector('textarea[name="body"]');
            const fromField    = emailForm.querySelector('select[name="from_email"]');

            let errorMsg = '';
            if (!fromField || !fromField.value)         errorMsg = 'Please select a sender email account.';
            else if (!toField || !toField.value.trim()) errorMsg = 'Please enter a recipient email address.';
            else if (!subjectField || !subjectField.value.trim()) errorMsg = 'Please enter a subject.';
            else if (!bodyField || !bodyField.value.trim())       errorMsg = 'Please enter a message body.';

            if (errorMsg) {
                showInlineError(errorMsg);
                return;
            }

            // Show sending state
            sendBtn.classList.add('loading');
            sendBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Sending…';
            sendBtn.disabled = true;

            try {
                const formData = new FormData(emailForm);
                const response = await fetch(emailForm.action || window.location.href, {
                    method: 'POST',
                    headers: { 'X-Requested-With': 'XMLHttpRequest' },
                    body: formData,
                });

                const data = await response.json();

                if (data.success) {
                    showSuccessPopup(data.to_email, data.redirect_url);
                } else {
                    // Server-side send failure
                    sendBtn.classList.remove('loading');
                    sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Send Email';
                    sendBtn.disabled = false;
                    showInlineError('Failed to send email: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                sendBtn.classList.remove('loading');
                sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Send Email';
                sendBtn.disabled = false;
                showInlineError('Network error — please check your connection and try again.');
            }
        });
    }

    // ── Success popup + redirect ────────────────────────────────────────
    function showSuccessPopup(toEmail, redirectUrl) {
        const overlay   = document.getElementById('successOverlay');
        const msgEl     = document.getElementById('successMsg');
        const fillEl    = document.getElementById('redirectFill');

        if (!overlay) return;

        // Personalise message
        if (msgEl) {
            msgEl.innerHTML = `Your email has been delivered to <strong>${toEmail}</strong>.`;
        }

        overlay.classList.add('show');

        // Animate the progress bar over 3 s, then redirect
        requestAnimationFrame(() => {
            if (fillEl) fillEl.style.width = '100%';
        });

        setTimeout(() => {
            window.location.href = redirectUrl;
        }, 3000);
    }

    // ── Inline validation error banner ─────────────────────────────────
    function showInlineError(message) {
        const existing = document.querySelector('.form-error-banner');
        if (existing) existing.remove();

        const div = document.createElement('div');
        div.className = 'form-error-banner';
        div.innerHTML = `<i class="fas fa-exclamation-circle"></i> ${message}`;
        div.style.cssText = [
            'background:rgba(192,90,74,0.1)',
            'color:#c05a4a',
            'border:1px solid rgba(192,90,74,0.25)',
            'padding:10px 16px',
            'border-radius:10px',
            'font-size:13px',
            'margin-bottom:16px',
            'display:flex',
            'align-items:center',
            'gap:8px',
            'animation:slideIn 0.3s ease',
        ].join(';');

        const header = document.querySelector('.page-header');
        if (header) header.insertAdjacentElement('afterend', div);
        setTimeout(() => div.remove(), 4000);
    }

    // ── Auto-dismiss server-rendered django messages ────────────────────
    document.querySelectorAll('.alert').forEach(msg => {
        setTimeout(() => {
            msg.style.transition = 'opacity 0.3s ease';
            msg.style.opacity = '0';
            setTimeout(() => msg.remove(), 300);
        }, 5000);
    });

    // ── Reset button on bfcache restore ────────────────────────────────
    window.addEventListener('pageshow', () => {
        if (sendBtn) {
            sendBtn.classList.remove('loading');
            sendBtn.disabled = false;
            sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Send Email';
        }
    });

    // ── Inject shared animation keyframe ───────────────────────────────
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideIn {
            from { opacity:0; transform:translateX(-12px); }
            to   { opacity:1; transform:translateX(0); }
        }
        .form-group input.error,
        .form-group textarea.error,
        .form-group select.error {
            border-color: #c05a4a !important;
            background: rgba(192,90,74,0.05) !important;
        }
    `;
    document.head.appendChild(style);
});