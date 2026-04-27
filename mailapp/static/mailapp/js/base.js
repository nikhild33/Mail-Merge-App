// base.js — Global custom confirm modal + nav interactions

// GLOBAL CONFIRM MODAL
(function () {
    'use strict';

    const overlay  = document.getElementById('dwConfirmOverlay');
    const titleEl  = document.getElementById('dwConfirmTitle');
    const msgEl    = document.getElementById('dwConfirmMsg');
    const okBtn    = document.getElementById('dwOkBtn');
    const cancelBtn = document.getElementById('dwCancelBtn');
    const iconWrap = document.getElementById('dwConfirmIconWrap');
    const iconEl   = document.getElementById('dwConfirmIcon');

    let _resolveCallback = null;

    function show({ title, msg, okText = 'Delete', isLogout = false }) {
        titleEl.textContent  = title;
        msgEl.textContent    = msg;
        okBtn.textContent    = okText;
        iconWrap.className = 'dw-confirm-icon-wrap' + (isLogout ? ' dw-logout' : '');
        iconEl.className   = isLogout ? 'fas fa-sign-out-alt' : 'fas fa-trash-alt';
        okBtn.className    = 'dw-btn-ok' + (isLogout ? ' dw-logout-ok' : '');
        overlay.classList.add('dw-show');
        return new Promise(resolve => { _resolveCallback = resolve; });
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

    window.dwConfirm = show;
})();


// LOGOUT — uses custom modal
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



// AUTO-WIRE: any element with data-confirm="..." triggers modal

document.addEventListener('DOMContentLoaded', function () {

    document.querySelectorAll('form[data-confirm]').forEach(form => {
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

    console.log('Docu-Weave Base UI · Elegance activated');
});



// SESSION SECURITY — 15-minute inactivity timeout
//
// Works alongside SessionSecurityMiddleware in middleware.py.
// Server-restart logout is handled by serve.py (flushes DB).
//
// IDLE_TIMEOUT_MS must match SESSION_COOKIE_AGE in settings.py.
(function () {
    'use strict';

    const IDLE_TIMEOUT_MS   = 10 * 60 * 1000;  
    const WARNING_BEFORE_MS = 30 * 1000;  
    function isLoggedIn() {
        return !!document.getElementById('logoutForm');
    }

    function forceLogout() {
        const form = document.getElementById('logoutForm');
        if (form) { form.submit(); }
        else { window.location.href = '/accounts/login/?reason=inactivity'; }
    }

    //  Warning banner 
    let warningBanner = null;

    function ensureBanner() {
        if (warningBanner) return;
        warningBanner = document.createElement('div');
        warningBanner.id = 'dw-idle-warning';
        warningBanner.innerHTML =
            '<span>\u26A0\uFE0F\u00A0 You will be signed out in ' +
            '<strong id="dw-idle-countdown">2:00</strong> due to inactivity.</span>' +
            '<button id="dw-idle-stay">Stay signed in</button>';

        Object.assign(warningBanner.style, {
            display: 'none', position: 'fixed', top: '0', left: '0', right: '0',
            zIndex: '999999', background: '#fff7e6', color: '#92400e',
            borderBottom: '2px solid #f59e0b', padding: '10px 20px',
            textAlign: 'center', fontSize: '14px', fontFamily: 'inherit',
            boxShadow: '0 2px 8px rgba(0,0,0,0.12)',
        });

        const btn = warningBanner.querySelector('#dw-idle-stay');
        Object.assign(btn.style, {
            marginLeft: '14px', padding: '4px 14px', borderRadius: '6px',
            border: 'none', background: '#2563eb', color: '#fff',
            cursor: 'pointer', fontSize: '13px', fontWeight: '600',
        });

        document.body.prepend(warningBanner);

        btn.addEventListener('click', function () {
            resetTimer();
            warningBanner.style.display = 'none';
            // Ping the server to reset _last_activity in the session
            fetch(window.location.href, { method: 'HEAD', credentials: 'same-origin' }).catch(() => {});
        });
    }

    function setCountdown(s) {
        const el = document.getElementById('dw-idle-countdown');
        if (el) el.textContent = Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
    }

    //  Timer logic 
    let idleTimer = null, countdownInt = null;

    function resetTimer() {
        clearTimeout(idleTimer);
        clearInterval(countdownInt);
        if (warningBanner) warningBanner.style.display = 'none';
        if (!isLoggedIn()) return;
        idleTimer = setTimeout(startWarning, IDLE_TIMEOUT_MS - WARNING_BEFORE_MS);
    }

    function startWarning() {
        ensureBanner();
        warningBanner.style.display = 'block';
        let s = Math.floor(WARNING_BEFORE_MS / 1000);
        setCountdown(s);
        countdownInt = setInterval(function () {
            s--;
            setCountdown(s);
            if (s <= 0) { clearInterval(countdownInt); forceLogout(); }
        }, 1000);
    }

    // Reset on any user activity
    [ 'keydown', 'mousedown', 'touchstart', 'scroll', 'click'].forEach(function (evt) {
        document.addEventListener(evt, resetTimer, { passive: true });
    });

    // ── Tab visibility — verify session when user returns to tab ─
    document.addEventListener('visibilitychange', function () {
        if (document.hidden || !isLoggedIn()) return;
        fetch(window.location.href, { method: 'HEAD', credentials: 'same-origin', redirect: 'follow' })
            .then(function (res) {
                if (res.url && res.url.indexOf('/login') !== -1) {
                    window.location.href = res.url +
                        (res.url.indexOf('?') === -1 ? '?' : '&') + 'reason=inactivity';
                }
            })
            .catch(() => {});
    });

    // ── fetch() interception — catch 401/403 on any AJAX call ───
    var _origFetch = window.fetch;
    window.fetch = function () {
        return _origFetch.apply(window, arguments)
            .then(function (res) {
                if (isLoggedIn() && (res.status === 401 || res.status === 403))
                    window.location.href = '/accounts/login/?reason=inactivity';
                return res;
            })
            .catch(function (err) { return Promise.reject(err); });
    };

    // ── XHR interception — legacy ajax fallback ──────────────────
    var _origOpen = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (method, url) {
        this.addEventListener('load', function () {
            if (isLoggedIn() && (this.status === 401 || this.status === 403))
                window.location.href = '/accounts/login/?reason=inactivity';
        });
        return _origOpen.apply(this, arguments);
    };

    resetTimer();

})();