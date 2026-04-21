// merge_history_detail.js

document.addEventListener('DOMContentLoaded', function () {

    // ── Auto-dismiss django messages ───────────────────────────────────
    document.querySelectorAll('.alert').forEach(msg => {
        setTimeout(() => {
            msg.style.transition = 'opacity 0.3s ease';
            msg.style.opacity = '0';
            setTimeout(() => msg.remove(), 300);
        }, 5000);
    });

    // ── ZIP delete confirm — handled by global dwConfirm in base.js via data-confirm attr
    // Forms that still need per-form data (file name) get it wired here
    document.querySelectorAll('.delete-form[data-file-name]').forEach(form => {
        if (!form.dataset.confirm) {
            const name = form.getAttribute('data-file-name') || 'this file';
            form.dataset.confirm      = `Delete "${name}" permanently? This cannot be undone.`;
            form.dataset.confirmTitle = 'Delete File?';
            form.dataset.confirmOk    = 'Delete';
        }
    });

    // ── ESC → back ────────────────────────────────────────────────────
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
            // If a field is in edit mode, ESC is handled by the field itself
            if (document.querySelector('.field-row.editing')) return;
            const back = document.querySelector('.back-arrow');
            if (back && back.href) window.location.href = back.href;
        }
    });

    // ═══════════════════════════════════════════════════════════════════
    // INLINE FIELD EDITOR
    // ═══════════════════════════════════════════════════════════════════
    const fieldsList = document.getElementById('fieldsList');
    if (!fieldsList) return;   // ZIP view — nothing to do

    const updateUrl      = fieldsList.dataset.updateUrl;
    const csrfToken      = document.getElementById('csrfToken')?.value || '';
    const saveAllBtn     = document.getElementById('saveAllBtn');
    const discardBtn     = document.getElementById('discardBtn');
    const editActionsBar = document.getElementById('editActionsBar');
    const editBarMsg     = document.getElementById('editBarMsg');

    // Tracks pending changes: { fieldName: newValue }
    const pendingEdits = {};

    function hasPending() {
        return Object.keys(pendingEdits).length > 0;
    }

    function refreshBar() {
        const count = Object.keys(pendingEdits).length;
        if (count > 0) {
            saveAllBtn.disabled = false;
            discardBtn.disabled = false;
            editBarMsg.textContent = `${count} field${count > 1 ? 's' : ''} edited — save to regenerate document`;
            editActionsBar.classList.add('has-changes');
        } else {
            saveAllBtn.disabled = true;
            discardBtn.disabled = true;
            editBarMsg.textContent = 'Click any field value to edit it';
            editActionsBar.classList.remove('has-changes');
        }
    }

    // ── Per-row wiring ─────────────────────────────────────────────────
    document.querySelectorAll('.field-row[data-field-name]').forEach(row => {
        const fieldName  = row.dataset.fieldName;
        const displayVal = row.querySelector('.field-display-val');
        const input      = row.querySelector('.field-edit-input');
        const dot        = row.querySelector('.field-changed-dot');
        const editBtn    = row.querySelector('.fld-edit-btn');
        const okBtn      = row.querySelector('.fld-ok-btn');
        const cancelBtn  = row.querySelector('.fld-cancel-btn');

        function enterEditMode() {
            displayVal.style.display = 'none';
            dot.style.display = 'none';
            input.style.display = 'block';
            editBtn.style.display   = 'none';
            okBtn.style.display     = 'inline-flex';
            cancelBtn.style.display = 'inline-flex';
            input.focus();
            input.select();
            row.classList.add('editing');
        }

        function exitEditMode(confirm) {
            if (confirm) {
                const newVal  = input.value.trim();
                const original = input.dataset.original;
                if (newVal !== original) {
                    pendingEdits[fieldName] = newVal;
                    displayVal.innerHTML = newVal || '<span class="empty-value">—</span>';
                    dot.style.display = 'inline';
                    row.classList.add('changed');
                } else {
                    // Value returned to original
                    delete pendingEdits[fieldName];
                    dot.style.display = 'none';
                    row.classList.remove('changed');
                }
            } else {
                // Cancel — restore whatever was showing before
                const revertTo = pendingEdits[fieldName] !== undefined
                    ? pendingEdits[fieldName]
                    : input.dataset.original;
                input.value = revertTo;
                if (pendingEdits[fieldName] !== undefined) dot.style.display = 'inline';
            }

            displayVal.style.display = 'block';
            input.style.display = 'none';
            editBtn.style.display   = 'inline-flex';
            okBtn.style.display     = 'none';
            cancelBtn.style.display = 'none';
            row.classList.remove('editing');
            refreshBar();
        }

        editBtn.addEventListener('click', enterEditMode);
        displayVal.addEventListener('dblclick', enterEditMode);

        okBtn.addEventListener('click',     () => exitEditMode(true));
        cancelBtn.addEventListener('click', () => exitEditMode(false));

        input.addEventListener('keydown', e => {
            if (e.key === 'Enter')  { e.preventDefault(); exitEditMode(true); }
            if (e.key === 'Escape') { e.preventDefault(); exitEditMode(false); }
        });
    });

    // ── Discard all ────────────────────────────────────────────────────
    discardBtn?.addEventListener('click', () => {
        document.querySelectorAll('.field-row.changed').forEach(row => {
            const fieldName  = row.dataset.fieldName;
            const input      = row.querySelector('.field-edit-input');
            const displayVal = row.querySelector('.field-display-val');
            const dot        = row.querySelector('.field-changed-dot');

            const original = input.dataset.original;
            input.value = original;
            displayVal.innerHTML = original || '<span class="empty-value">—</span>';
            dot.style.display = 'none';
            row.classList.remove('changed');
            delete pendingEdits[fieldName];
        });
        refreshBar();
        showToast('All changes discarded.', 'info');
    });

    // ── Save all ───────────────────────────────────────────────────────
    saveAllBtn?.addEventListener('click', async () => {
        if (!hasPending()) return;

        // Confirm any row still in edit mode first
        document.querySelectorAll('.field-row.editing').forEach(row => {
            row.querySelector('.fld-ok-btn')?.click();
        });

        if (!hasPending()) return;

        const overlay = document.getElementById('savingOverlay');
        overlay.style.display = 'flex';
        saveAllBtn.disabled = true;
        discardBtn.disabled = true;

        try {
            const response = await fetch(updateUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                },
                body: JSON.stringify({ fields: { ...pendingEdits } }),
            });

            const data = await response.json();

            if (data.success) {
                data.updated_fields.forEach(({ name, value }) => {
                    const row = document.querySelector(`.field-row[data-field-name="${CSS.escape(name)}"]`);
                    if (row) {
                        const inp = row.querySelector('.field-edit-input');
                        const d   = row.querySelector('.field-changed-dot');
                        inp.dataset.original = value;
                        d.style.display = 'none';
                        row.classList.remove('changed');
                    }
                    delete pendingEdits[name];
                });
                refreshBar();
                showToast('Changes saved — document regenerated successfully.', 'success');
            } else {
                showToast('Error: ' + (data.error || 'Save failed. Please try again.'), 'error');
                saveAllBtn.disabled = false;
                discardBtn.disabled = false;
            }
        } catch (err) {
            showToast('Network error — please check your connection and try again.', 'error');
            saveAllBtn.disabled = false;
            discardBtn.disabled = false;
        } finally {
            overlay.style.display = 'none';
        }
    });

    // ── Toast notification ─────────────────────────────────────────────
    function showToast(message, type = 'success') {
        const existing = document.querySelector('.field-edit-toast');
        if (existing) existing.remove();

        const icons = { success: 'fa-check-circle', error: 'fa-exclamation-circle', info: 'fa-info-circle' };
        const toast = document.createElement('div');
        toast.className = `field-edit-toast toast-${type}`;
        toast.innerHTML = `<i class="fas ${icons[type] || icons.info}"></i><span>${message}</span>`;
        document.body.appendChild(toast);

        requestAnimationFrame(() => toast.classList.add('toast-visible'));
        setTimeout(() => {
            toast.classList.remove('toast-visible');
            setTimeout(() => toast.remove(), 400);
        }, 4000);
    }

    refreshBar();
});