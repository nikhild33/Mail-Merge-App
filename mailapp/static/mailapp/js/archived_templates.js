// archived_templates.js - Archived Templates page

document.addEventListener('DOMContentLoaded', function () {

    // ===== FILTER FUNCTIONS =====
    const categoryFilter = document.getElementById('categoryFilter');
    const sortFilter = document.getElementById('sortBy');
    const clearFiltersBtn = document.querySelector('.clear-filters');

    if (categoryFilter) {
        categoryFilter.addEventListener('change', function () {
            const category = this.value;
            const sort = sortFilter ? sortFilter.value : '';
            let url = window.location.pathname + '?';
            if (category) url += 'category=' + encodeURIComponent(category) + '&';
            if (sort) url += 'sort=' + encodeURIComponent(sort) + '&';
            url = url.replace(/[?&]$/, '');
            window.location.href = url;
        });
    }

    if (sortFilter) {
        sortFilter.addEventListener('change', function () {
            const category = categoryFilter ? categoryFilter.value : '';
            const sort = this.value;
            let url = window.location.pathname + '?';
            if (category) url += 'category=' + encodeURIComponent(category) + '&';
            if (sort) url += 'sort=' + encodeURIComponent(sort) + '&';
            url = url.replace(/[?&]$/, '');
            window.location.href = url;
        });
    }

    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener('click', function (e) {
            e.preventDefault();
            window.location.href = window.location.pathname;
        });
    }

    // ===== LIVE SEARCH =====
    const searchInput = document.getElementById('liveSearch');
    const cards = document.querySelectorAll('.template-card');
    const noSearchResults = document.getElementById('noSearchResults');
    const searchQuerySpan = document.getElementById('searchQuery');
    const clearSearchBtn = document.getElementById('clearSearchBtn');
    const initialEmptyState = document.getElementById('initialEmptyState');

    function updateSearchResults() {
        if (!searchInput) return;
        const query = searchInput.value.toLowerCase();
        let visibleCount = 0;

        cards.forEach(card => {
            const nameElement = card.querySelector('.template-name');
            if (nameElement && nameElement.dataset.name) {
                const name = nameElement.dataset.name;
                if (name.includes(query)) {
                    card.style.display = '';
                    visibleCount++;
                } else {
                    card.style.display = 'none';
                }
            }
        });

        if (query.length > 0 && visibleCount === 0 && cards.length > 0) {
            if (initialEmptyState) initialEmptyState.style.display = 'none';
            if (noSearchResults) {
                noSearchResults.style.display = 'block';
                if (searchQuerySpan) searchQuerySpan.textContent = query;
            }
        } else {
            if (noSearchResults) noSearchResults.style.display = 'none';
            if (cards.length === 0 && initialEmptyState) initialEmptyState.style.display = 'block';
        }
    }

    if (searchInput) searchInput.addEventListener('keyup', updateSearchResults);

    if (clearSearchBtn) {
        clearSearchBtn.addEventListener('click', function () {
            if (searchInput) {
                searchInput.value = '';
                updateSearchResults();
                searchInput.focus();
            }
        });
    }

    // ===== AUTO-HIDE MESSAGES =====
    const alertMessages = document.querySelectorAll('.alert');
    alertMessages.forEach(message => {
        setTimeout(() => {
            message.style.opacity = '0';
            message.style.transform = 'translateX(-10px)';
            message.style.transition = 'all 0.3s ease';
            setTimeout(() => { if (message.parentNode) message.remove(); }, 300);
        }, 4000);
    });

    // ===== MANAGE ARCHIVED DROPDOWN + BULK MODE =====
    const manageBtn          = document.getElementById('manageTemplatesBtn');
    const manageDropdown     = document.getElementById('manageDropdown');
    const bulkToolbar        = document.getElementById('bulkToolbar');
    const cancelManageBtn    = document.getElementById('cancelManageBtn');
    const selectAllCheckbox  = document.getElementById('selectAllCheckbox');
    const bulkCountSpan      = document.getElementById('bulkCount');
    const checkboxWrappers   = document.querySelectorAll('.template-checkbox-wrapper');
    const templateCheckboxes = document.querySelectorAll('.template-checkbox');
    const bulkActionInput    = document.getElementById('bulkActionInput');
    const bulkActionForm     = document.getElementById('bulkActionForm');

    let bulkModeActive      = false;
    let dropdownOpen        = false;
    let outsideClickHandler = null;

    // ── helpers ──────────────────────────────────────────────────────────

    function isSelectionClick(target) {
        if (!target) return false;
        return (
            target.classList.contains('template-checkbox') ||
            target === selectAllCheckbox ||
            !!target.closest('.template-checkbox-wrapper') ||
            !!target.closest('.bulk-toolbar')
        );
    }

    function attachOutsideClickHandler() {
        detachOutsideClickHandler();
        outsideClickHandler = function (e) {
            const wrap = document.getElementById('manageTemplatesWrap');
            if (wrap && wrap.contains(e.target)) return;
            if (isSelectionClick(e.target)) return;
            // Any other page click → close panel only, keep bulk mode active
            closeDropdownPanel();
        };
        // Defer one tick so the opening click doesn't immediately close the dropdown
        setTimeout(function () {
            document.addEventListener('click', outsideClickHandler);
        }, 0);
    }

    function detachOutsideClickHandler() {
        if (outsideClickHandler) {
            document.removeEventListener('click', outsideClickHandler);
            outsideClickHandler = null;
        }
    }

    function openDropdownPanel() {
        if (!manageDropdown) return;
        dropdownOpen = true;
        manageDropdown.style.display = 'block';
        if (manageBtn) manageBtn.classList.add('active');
        attachOutsideClickHandler();
    }

    function closeDropdownPanel() {
        if (!manageDropdown) return;
        dropdownOpen = false;
        manageDropdown.style.display = 'none';
        if (!bulkModeActive && manageBtn) manageBtn.classList.remove('active');
        detachOutsideClickHandler();
    }

    function enterBulkMode() {
        bulkModeActive = true;
        if (bulkToolbar) bulkToolbar.style.display = 'flex';
        checkboxWrappers.forEach(w => { w.style.display = 'flex'; });
        updateBulkCount();
    }

    function exitBulkMode() {
        bulkModeActive = false;
        templateCheckboxes.forEach(cb => { cb.checked = false; });
        if (selectAllCheckbox) {
            selectAllCheckbox.checked       = false;
            selectAllCheckbox.indeterminate = false;
        }
        if (bulkToolbar) bulkToolbar.style.display = 'none';
        checkboxWrappers.forEach(w => { w.style.display = 'none'; });
        if (manageBtn) manageBtn.classList.remove('active');
        closeDropdownPanel();
        updateBulkCount();
    }

    function updateBulkCount() {
        const checked = document.querySelectorAll('.template-checkbox:checked').length;
        if (bulkCountSpan) bulkCountSpan.textContent = checked + ' selected';
    }

    // ── Manage button ─────────────────────────────────────────────────────
    if (manageBtn) {
        manageBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            if (dropdownOpen) {
                // Already open → second click cancels everything
                exitBulkMode();
            } else if (bulkModeActive) {
                // Bulk active but dropdown closed → re-open to pick action
                openDropdownPanel();
            } else {
                // Fresh activation
                enterBulkMode();
                openDropdownPanel();
            }
        });
    }

    // Cancel item inside the dropdown
    if (cancelManageBtn) {
        cancelManageBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            exitBulkMode();
        });
    }

    // ── Select All ────────────────────────────────────────────────────────
    if (selectAllCheckbox) {
        selectAllCheckbox.addEventListener('change', function () {
            const visibleCards = document.querySelectorAll('.template-card:not([style*="display: none"])');
            visibleCards.forEach(card => {
                const cb = card.querySelector('.template-checkbox');
                if (cb) cb.checked = this.checked;
            });
            updateBulkCount();
        });
    }

    templateCheckboxes.forEach(cb => {
        cb.addEventListener('change', function () {
            updateBulkCount();
            const total   = templateCheckboxes.length;
            const checked = document.querySelectorAll('.template-checkbox:checked').length;
            if (selectAllCheckbox) {
                selectAllCheckbox.checked       = checked === total && total > 0;
                selectAllCheckbox.indeterminate = checked > 0 && checked < total;
            }
        });
    });

    // ── Unarchive (dropdown) ──────────────────────────────────────────────
    const unarchiveBtn = document.getElementById('bulkUnarchiveBtn');
    if (unarchiveBtn) {
        unarchiveBtn.addEventListener('click', async function (e) {
            e.stopPropagation();
            closeDropdownPanel();
            const checked = document.querySelectorAll('.template-checkbox:checked').length;
            if (checked === 0) {
                await window.dwConfirm({
                    title: 'No Templates Selected',
                    msg: 'Please select at least one template to unarchive.',
                    okText: 'OK',
                });
                openDropdownPanel();
                return;
            }
            const confirmed = await window.dwConfirm({
                title: 'Unarchive Templates?',
                msg: `Unarchive ${checked} selected template(s)? They will become visible again in the active Templates Library.`,
                okText: 'Unarchive',
            });
            if (confirmed && bulkActionInput && bulkActionForm) {
                bulkActionInput.value = 'unarchive';
                bulkActionForm.submit();
            }
        });
    }

    // ── Delete (dropdown) ─────────────────────────────────────────────────
    const deleteBtn = document.getElementById('bulkDeleteBtn');
    if (deleteBtn) {
        deleteBtn.addEventListener('click', async function (e) {
            e.stopPropagation();
            closeDropdownPanel();
            const checked = document.querySelectorAll('.template-checkbox:checked').length;
            if (checked === 0) {
                await window.dwConfirm({
                    title: 'No Templates Selected',
                    msg: 'Please select at least one template to delete.',
                    okText: 'OK',
                });
                openDropdownPanel();
                return;
            }
            const confirmed = await window.dwConfirm({
                title: 'Delete Templates?',
                msg: `Permanently delete ${checked} selected template(s)? This cannot be undone.`,
                okText: 'Delete',
            });
            if (confirmed && bulkActionInput && bulkActionForm) {
                bulkActionInput.value = 'delete';
                bulkActionForm.submit();
            }
        });
    }

    // ── Single unarchive — one dwConfirm, no double dialog ────────────────
    document.querySelectorAll('.unarchive-single-form').forEach(form => {
        form.addEventListener('submit', async function (e) {
            e.preventDefault();
            const title   = this.querySelector('[name="confirm_title"]')?.value || 'Unarchive Template?';
            const message = this.querySelector('[name="confirm_msg"]')?.value   || 'Unarchive this template?';
            const confirmed = await window.dwConfirm({ title, msg: message, okText: 'Unarchive' });
            if (confirmed) this.submit();
        });
    });

    // Single delete — handled by base.js data-confirm auto-wire

});