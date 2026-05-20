// email_account_add.js

document.addEventListener('DOMContentLoaded', function () {

    // ── Provider pills ──────────────────────────────────────────────
    const pills        = document.querySelectorAll('.provider-pill');
    const providerInput = document.getElementById('providerInput');
    const hiddenHost   = document.getElementById('hiddenSmtpHost');
    const hiddenPort   = document.getElementById('hiddenSmtpPort');
    const advHost      = document.getElementById('advSmtpHost');
    const advPort      = document.getElementById('advSmtpPort');
    const pwHint       = document.getElementById('pwHint');

    const hintsByProvider = {
        gmail: '<a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener" class="hint-link"><i class="fas fa-external-link-alt"></i> Generate Gmail App Password</a> &nbsp;·&nbsp; 2-Step Verification must be ON',
        outlook: '<a href="https://account.microsoft.com/security" target="_blank" rel="noopener" class="hint-link"><i class="fas fa-external-link-alt"></i> Outlook App Password</a> &nbsp;·&nbsp; Use your Microsoft account password or app password',
        custom: 'Enter the app password or SMTP password for your mail provider',
    };

    function selectProvider(pill) {
        pills.forEach(p => p.classList.remove('active'));
        pill.classList.add('active');

        const provider = pill.dataset.provider;
        const host     = pill.dataset.host;
        const port     = pill.dataset.port;

        if (providerInput) providerInput.value = provider;
        if (hiddenHost)    hiddenHost.value    = host;
        if (hiddenPort)    hiddenPort.value    = port;
        if (advHost)       advHost.value       = host;
        if (advPort)       advPort.value       = port;
        if (pwHint)        pwHint.innerHTML    = hintsByProvider[provider] || hintsByProvider.custom;
    }

    pills.forEach(pill => {
        pill.addEventListener('click', () => selectProvider(pill));
    });

    // Init: select the right pill based on pre-existing provider value
    const currentProvider = providerInput ? providerInput.value : 'gmail';
    const activePill = document.querySelector(`.provider-pill[data-provider="${currentProvider}"]`);
    if (activePill) selectProvider(activePill);

    // ── Advanced options toggle ─────────────────────────────────────
    const advToggle = document.getElementById('advancedToggle');
    const advBody   = document.getElementById('advancedBody');
    const advArrow  = document.getElementById('advancedArrow');

    if (advToggle) {
        advToggle.addEventListener('click', function () {
            const open = advBody.classList.toggle('open');
            advArrow.classList.toggle('open', open);
            advToggle.classList.toggle('open', open);
        });
    }

    // ── Quick badges inside Advanced fill host/port ─────────────────
    document.querySelectorAll('.badge').forEach(badge => {
        badge.addEventListener('click', function () {
            if (advHost) advHost.value = this.dataset.host;
            if (advPort) advPort.value = this.dataset.port;
            if (hiddenHost) hiddenHost.value = this.dataset.host;
            if (hiddenPort) hiddenPort.value = this.dataset.port;
        });
    });

    // ── Sync Advanced fields → hidden inputs before submit ─────────
    const advName     = document.getElementById('advName');
    const advUsername = document.getElementById('advUsername');
    const advUseTls   = document.getElementById('advUseTls');
    const advIsActive = document.getElementById('advIsActive');
    const hiddenName     = document.getElementById('hiddenName');
    const hiddenUsername = document.getElementById('hiddenUsername');
    const hiddenUseTls   = document.getElementById('hiddenUseTls');
    const hiddenIsActive = document.getElementById('hiddenIsActive');
    const displayEmail   = document.getElementById('displayEmail');

    const form = document.getElementById('emailAccountForm');
    if (form) {
        form.addEventListener('submit', function () {
            // Account label: use advanced field if filled, else auto-generate from email
            const nameVal = advName && advName.value.trim();
            if (hiddenName) {
                hiddenName.value = nameVal || (displayEmail ? (displayEmail.value.split('@')[0] || 'Email Account') : 'Email Account');
            }

            // SMTP username: use advanced field if filled, else use display email
            const usernameVal = advUsername && advUsername.value.trim();
            if (hiddenUsername) {
                hiddenUsername.value = usernameVal || (displayEmail ? displayEmail.value : '');
            }

            // Advanced SMTP host/port (may have been edited)
            if (advHost && hiddenHost)  hiddenHost.value = advHost.value;
            if (advPort && hiddenPort)  hiddenPort.value = advPort.value;

            // TLS and Active checkboxes
            if (advUseTls && hiddenUseTls)   hiddenUseTls.value   = advUseTls.checked   ? 'on' : 'off';
            if (advIsActive && hiddenIsActive) hiddenIsActive.value = advIsActive.checked ? 'on' : 'off';

            // Loading state
            const submitBtn = document.querySelector('.btn-save');
            if (submitBtn) {
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Saving…';
                submitBtn.style.pointerEvents = 'none';
                submitBtn.style.opacity = '0.75';
            }
        });
    }

    // ── Password eye toggle ─────────────────────────────────────────
    const pwEye     = document.getElementById('pwEye');
    const pwEyeIcon = document.getElementById('pwEyeIcon');
    const pwInput   = document.getElementById('passwordInput');

    if (pwEye && pwInput) {
        pwEye.addEventListener('click', function () {
            const isHidden = pwInput.type === 'password';
            pwInput.type = isHidden ? 'text' : 'password';
            pwEyeIcon.className = isHidden ? 'fas fa-eye-slash' : 'fas fa-eye';
            pwInput.focus();
        });
    }
});