// base.js — Global custom confirm modal + nav interactions

// ═══════════════════════════════════════════════════════════════
// GLOBAL CONFIRM MODAL
// ═══════════════════════════════════════════════════════════════
(function () {
    'use strict';

    const overlay  = document.getElementById('dwConfirmOverlay');
    const titleEl  = document.getElementById('dwConfirmTitle');
    const msgEl    = document.getElementById('dwConfirmMsg');
    const okBtn    = document.getElementById('dwOkBtn');
    const cancelBtn = document.getElementById('dwCancelBtn');
    const iconWrap = document.getElementById('dwConfirmIconWrap');
    const iconEl   = document.getElementById('dwConfirmIcon');

    // Internal state
    let _resolveCallback = null;

    function show({ title, msg, okText = 'Delete', isLogout = false }) {
        titleEl.textContent  = title;
        msgEl.textContent    = msg;
        okBtn.textContent    = okText;

        // Style variant
        iconWrap.className = 'dw-confirm-icon-wrap' + (isLogout ? ' dw-logout' : '');
        iconEl.className   = isLogout ? 'fas fa-sign-out-alt' : 'fas fa-trash-alt';
        okBtn.className    = 'dw-btn-ok' + (isLogout ? ' dw-logout-ok' : '');

        overlay.classList.add('dw-show');

        return new Promise(resolve => {
            _resolveCallback = resolve;
        });
    }

    function hide(result) {
        overlay.classList.remove('dw-show');
        if (_resolveCallback) { _resolveCallback(result); _resolveCallback = null; }
    }

    okBtn.addEventListener('click',     () => hide(true));
    cancelBtn.addEventListener('click', () => hide(false));
    overlay.addEventListener('click', e => { if (e.target === overlay) hide(false); });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && overlay.classList.contains('dw-show')) hide(false);
    });

    // Expose globally
    window.dwConfirm = show;
})();


// ═══════════════════════════════════════════════════════════════
// LOGOUT — uses custom modal
// ═══════════════════════════════════════════════════════════════
async function handleLogout(event) {
    event.preventDefault();
    const confirmed = await window.dwConfirm({
        title:    'Sign Out?',
        msg:      'Are you sure you want to sign out of Docu-Weave?',
        okText:   'Sign Out',
        isLogout: true,
    });
    if (confirmed) {
        event.target.closest('form').submit();
    }
    return false;
}
window.handleLogout = handleLogout;


// ═══════════════════════════════════════════════════════════════
// AUTO-WIRE: any element with data-confirm="..." triggers modal
// Usage in HTML:
//   <form data-confirm="Delete this?" data-confirm-title="Delete?">
//   <button data-confirm="..." data-confirm-title="...">
// ═══════════════════════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', function () {

    // Wire all forms that have data-confirm attribute
    document.querySelectorAll('form[data-confirm]').forEach(form => {
        // Remove any legacy onsubmit attribute so they don't conflict
        form.removeAttribute('onsubmit');

        form.addEventListener('submit', async function (e) {
            e.preventDefault();
            const msg   = this.dataset.confirm      || 'This action cannot be undone.';
            const title = this.dataset.confirmTitle || 'Are you sure?';
            const ok    = this.dataset.confirmOk    || 'Delete';
            const confirmed = await window.dwConfirm({ title, msg, okText: ok });
            if (confirmed) this.submit();
        });
    });

    // Nav interactions (kept from original)
    console.log('Docu-Weave Base UI · Elegance activated');
});