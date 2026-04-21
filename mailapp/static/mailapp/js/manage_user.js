// manage_user.js - Separate JavaScript file for Manage Users page

document.addEventListener('DOMContentLoaded', function() {
    
    // ===== TAB SWITCHING FUNCTIONALITY =====
    function switchTab(tabName, btn) {
        // Hide all panels
        document.querySelectorAll('.tab-panel').forEach(panel => {
            panel.classList.remove('active');
        });
        // Deactivate all buttons
        document.querySelectorAll('.tab-btn').forEach(button => {
            button.classList.remove('active');
        });
        // Show selected panel and activate button
        const targetPanel = document.getElementById('tab-' + tabName);
        if (targetPanel) {
            targetPanel.classList.add('active');
        }
        if (btn) {
            btn.classList.add('active');
        }
        // Persist active tab in URL hash
        history.replaceState(null, '', '#' + tabName);
    }
    
    // Attach click handlers to tab buttons
    const tabBtns = document.querySelectorAll('.tab-btn');
    tabBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const tabName = this.getAttribute('data-tab');
            if (tabName) {
                switchTab(tabName, this);
            }
        });
    });
    
    // On load: restore tab from URL hash
    (function() {
        const hash = location.hash.replace('#', '');
        const validTabs = ['templates', 'create', 'assign', 'users'];
        if (validTabs.includes(hash)) {
            const btn = document.querySelector(`.tab-btn[data-tab="${hash}"]`);
            if (btn) switchTab(hash, btn);
        }
    })();
    
    // ===== AUTO-HIDE MESSAGES =====
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
        setTimeout(() => {
            if (message && message.parentNode) {
                message.style.opacity = '0';
                message.style.transform = 'translateX(-10px)';
                message.style.transition = 'all 0.3s ease';
                setTimeout(() => {
                    if (message.parentNode) message.remove();
                }, 300);
            }
        }, 4000);
    });
    
    // ===== TEMPLATE SEARCH FUNCTIONALITY =====
    const templateSearchInput = document.getElementById('templateSearchInput');
    const templateRows = document.querySelectorAll('.template-row');
    const noTemplateResults = document.getElementById('noTemplateResults');
    const clearTemplateSearch = document.getElementById('clearTemplateSearch');
    const templateSearchQuery = document.getElementById('templateSearchQuery');
    const templatesTable = document.getElementById('templatesTable');
    
    if (templateSearchInput) {
        function filterTemplates() {
            const query = templateSearchInput.value.toLowerCase().trim();
            let visibleCount = 0;
            
            templateRows.forEach(row => {
                const templateName = row.getAttribute('data-template-name');
                if (templateName && templateName.includes(query)) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
            });
            
            // Show/hide no results message
            if (query.length > 0 && visibleCount === 0) {
                if (noTemplateResults) {
                    if (templatesTable) templatesTable.style.display = 'none';
                    noTemplateResults.style.display = 'block';
                    if (templateSearchQuery) templateSearchQuery.textContent = query;
                }
                if (clearTemplateSearch) {
                    clearTemplateSearch.style.display = 'flex';
                }
            } else {
                if (noTemplateResults) {
                    if (templatesTable) templatesTable.style.display = '';
                    noTemplateResults.style.display = 'none';
                }
                if (clearTemplateSearch) {
                    if (query.length === 0) {
                        clearTemplateSearch.style.display = 'none';
                    } else {
                        clearTemplateSearch.style.display = 'flex';
                    }
                }
            }
        }
        
        templateSearchInput.addEventListener('keyup', filterTemplates);
        
        // Clear search functionality
        if (clearTemplateSearch) {
            clearTemplateSearch.addEventListener('click', function() {
                templateSearchInput.value = '';
                filterTemplates();
                templateSearchInput.focus();
            });
        }
    }
    
    // ===== TOGGLE FORM SUBMISSION =====
    const toggleCheckboxes = document.querySelectorAll('.toggle-checkbox');
    toggleCheckboxes.forEach(checkbox => {
        checkbox.addEventListener('change', function() {
            const form = this.closest('.toggle-form');
            if (form) {
                form.submit();
            }
        });
    });
    
    // Revoke and delete user confirmations now handled globally by base.js (data-confirm attribute)
    
    // ===== CREATE USER FORM VALIDATION =====
    const createUserForm = document.getElementById('createUserForm');
    if (createUserForm) {
        createUserForm.addEventListener('submit', function(e) {
            const username = this.querySelector('input[name="username"]');
            const password = this.querySelector('input[name="password"]');
            
            if (username && !username.value.trim()) {
                e.preventDefault();
                username.classList.add('error');
                username.focus();
                return false;
            }
            if (password && !password.value.trim()) {
                e.preventDefault();
                password.classList.add('error');
                password.focus();
                return false;
            }
            
            // Show loading state
            const submitBtn = this.querySelector('.btn-submit');
            if (submitBtn) {
                submitBtn.classList.add('loading');
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Creating...';
                submitBtn.disabled = true;
            }
        });
    }
    
    // ===== MULTI-SELECT PICKER — ASSIGN TEMPLATE =====
    (function() {
        const form = document.getElementById('assignTemplateForm');
        if (!form) return;

        const submitBtn  = document.getElementById('assignSubmitBtn');
        const summaryTxt = document.getElementById('assignSummaryText');
        const userCountEl = document.getElementById('userCount');
        const tmplCountEl = document.getElementById('templateCount');

        // Wire each picker block
        function initPicker(listId, searchId, checkClass, countEl) {
            const list   = document.getElementById(listId);
            const search = document.getElementById(searchId);
            if (!list || !search) return;

            const items = list.querySelectorAll('.picker-item');

            // Click row to toggle checkbox
            items.forEach(item => {
                item.addEventListener('click', function() {
                    const cb = this.querySelector('.picker-checkbox');
                    if (!cb) return;
                    cb.checked = !cb.checked;
                    this.classList.toggle('picker-selected', cb.checked);
                    updateCounts();
                });
            });

            // Search filtering
            search.addEventListener('input', function() {
                const q = this.value.toLowerCase().trim();
                items.forEach(item => {
                    const name = (item.dataset.name || '').toLowerCase();
                    item.classList.toggle('picker-hidden', q.length > 0 && !name.includes(q));
                });
            });

            // Select-all / clear buttons scoped to this picker block
            list.closest('.picker-block').querySelectorAll('.picker-select-all, .picker-clear').forEach(btn => {
                btn.addEventListener('click', function(e) {
                    e.preventDefault();
                    const isSelectAll = this.classList.contains('picker-select-all');
                    items.forEach(item => {
                        if (item.classList.contains('picker-hidden')) return;
                        const cb = item.querySelector('.picker-checkbox');
                        if (!cb) return;
                        cb.checked = isSelectAll;
                        item.classList.toggle('picker-selected', isSelectAll);
                    });
                    updateCounts();
                });
            });
        }

        function updateCounts() {
            const userChecked  = form.querySelectorAll('.user-checkbox:checked').length;
            const tmplChecked  = form.querySelectorAll('.template-checkbox:checked').length;

            if (userCountEl)  userCountEl.textContent  = userChecked  + ' selected';
            if (tmplCountEl)  tmplCountEl.textContent  = tmplChecked  + ' selected';

            const ready = userChecked > 0 && tmplChecked > 0;
            if (submitBtn) submitBtn.disabled = !ready;

            if (summaryTxt) {
                if (ready) {
                    const combos = userChecked * tmplChecked;
                    summaryTxt.innerHTML =
                        `Assign <strong>${tmplChecked} template${tmplChecked > 1 ? 's' : ''}</strong>` +
                        ` to <strong>${userChecked} user${userChecked > 1 ? 's' : ''}</strong>` +
                        ` &mdash; <strong>${combos}</strong> assignment${combos > 1 ? 's' : ''} total`;
                } else {
                    summaryTxt.innerHTML = 'Select users and templates above to assign';
                }
            }
        }

        initPicker('userList',     'userSearch',     'user-checkbox',     userCountEl);
        initPicker('templateList', 'templateSearch', 'template-checkbox', tmplCountEl);
        updateCounts();

        // Submit: show loading
        form.addEventListener('submit', function(e) {
            const userChecked  = form.querySelectorAll('.user-checkbox:checked').length;
            const tmplChecked  = form.querySelectorAll('.template-checkbox:checked').length;
            if (!userChecked || !tmplChecked) {
                e.preventDefault();
                return;
            }
            if (submitBtn) {
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Assigning…';
                submitBtn.style.pointerEvents = 'none';
                submitBtn.style.opacity = '0.7';
            }
        });
    })();
    
    // Remove error styling on input
    const errorInputs = document.querySelectorAll('.form-group input, .form-group select');
    errorInputs.forEach(input => {
        input.addEventListener('input', function() {
            this.classList.remove('error');
        });
    });
    
    // Add loading styles
    const style = document.createElement('style');
    style.textContent = `
        .btn-submit.loading {
            pointer-events: none;
            opacity: 0.7;
        }
        .form-group input.error,
        .form-group select.error {
            border-color: #c05a4a !important;
            background: rgba(192, 90, 74, 0.05) !important;
        }
    `;
    document.head.appendChild(style);
});