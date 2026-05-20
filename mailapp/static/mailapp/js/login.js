// login.js - Login page functionality

// ── Role switcher ──────────────────────────────────────────────────────
function setRole(role) {
    const roleInput = document.getElementById('roleInput');
    if (roleInput) roleInput.value = role;

    const btnUser  = document.getElementById('btnUser');
    const btnAdmin = document.getElementById('btnAdmin');

    if (btnUser)  btnUser.classList.toggle('active-user',  role === 'user');
    if (btnAdmin) btnAdmin.classList.toggle('active-admin', role === 'admin');

    const loginTitle = document.getElementById('loginTitle');
    if (loginTitle) loginTitle.textContent = role === 'admin' ? 'Admin Portal' : 'Welcome Back';
}

window.setRole = setRole;

// ── Init ───────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function () {

    // Restore selected role (from server after failed login)
    setRole(window.selectedRole || 'user');

    // ── Password eye toggle ─────────────────────────────────────────
    const eyeToggle = document.getElementById('eyeToggle');
    const eyeOpen   = document.getElementById('eyeOpen');
    const eyeClosed = document.getElementById('eyeClosed');

    // Django renders the password field as id_password
    const pwdInput  = document.getElementById('id_password');

    if (eyeToggle && pwdInput) {
        eyeToggle.addEventListener('click', function () {
            const isHidden = pwdInput.type === 'password';
            pwdInput.type = isHidden ? 'text' : 'password';

            // Swap icons
            if (eyeOpen)   eyeOpen.style.display   = isHidden ? 'none'  : 'block';
            if (eyeClosed) eyeClosed.style.display  = isHidden ? 'block' : 'none';

            // Keep focus on password field
            pwdInput.focus();
        });
    }

    // ── Submit button loading state ─────────────────────────────────
    // Only disable the button AFTER form submission starts so the button
    // value is included in POST (disabled buttons are excluded from POST data).
    // Also: don't disable if there are already errors on the page —
    // that means we just came back from a failed login and the user is retrying.
    const loginForm = document.getElementById('loginForm');
    const submitBtn = document.getElementById('submitBtn');
    const hasErrors = document.getElementById('errorBox') !== null;

    if (loginForm && submitBtn && !hasErrors) {
        loginForm.addEventListener('submit', function () {
            // Use pointer-events instead of disabled so the button value
            // is still submitted but appears non-interactive
            submitBtn.textContent = 'Logging in…';
            submitBtn.style.pointerEvents = 'none';
            submitBtn.style.opacity = '0.75';
        });
    }

    // ── Auto-focus username field ───────────────────────────────────
    const usernameInput = document.getElementById('id_username');
    if (usernameInput && !usernameInput.value) {
        usernameInput.focus();
    } else if (usernameInput && usernameInput.value) {
        // Username already filled (e.g. after failed login) — focus password
        const pwdField = document.getElementById('id_password');
        if (pwdField) pwdField.focus();
    }

    // ── Banner fade-out after 4 seconds (error and warn banners) ──
    document.querySelectorAll('.login-banner, #errorBox').forEach(banner => {
        setTimeout(() => {
            banner.style.transition = 'opacity 0.6s ease, transform 0.6s ease, max-height 0.5s ease, margin 0.5s ease';
            banner.style.opacity = '0';
            banner.style.transform = 'translateY(-6px)';
            banner.style.maxHeight = '0';
            banner.style.marginBottom = '0';
            banner.style.overflow = 'hidden';
            setTimeout(() => { if (banner.parentNode) banner.remove(); }, 600);
        }, 4000);
    });
});