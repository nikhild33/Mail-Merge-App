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
    
    // ===== DELETE CONFIRMATION FOR REVOKE FORMS =====
    const revokeForms = document.querySelectorAll('.revoke-form');
    revokeForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const username = this.getAttribute('data-username') || 'this user';
            const confirmMessage = `Revoke template access from ${username}?`;
            if (!confirm(confirmMessage)) {
                e.preventDefault();
            }
        });
    });
    
    // ===== DELETE CONFIRMATION FOR DELETE USER FORMS =====
    const deleteUserForms = document.querySelectorAll('.delete-user-form');
    deleteUserForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const username = this.getAttribute('data-username') || 'this user';
            const confirmMessage = `Delete user ${username}? This action cannot be undone.`;
            if (!confirm(confirmMessage)) {
                e.preventDefault();
            }
        });
    });
    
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
    
    // ===== ASSIGN TEMPLATE FORM VALIDATION =====
    const assignTemplateForm = document.getElementById('assignTemplateForm');
    if (assignTemplateForm) {
        assignTemplateForm.addEventListener('submit', function(e) {
            const userSelect = this.querySelector('select[name="user_id"]');
            const templateSelect = this.querySelector('select[name="template_id"]');
            
            if (userSelect && !userSelect.value) {
                e.preventDefault();
                userSelect.classList.add('error');
                userSelect.focus();
                return false;
            }
            if (templateSelect && !templateSelect.value) {
                e.preventDefault();
                templateSelect.classList.add('error');
                templateSelect.focus();
                return false;
            }
            
            // Show loading state
            const submitBtn = this.querySelector('.btn-submit');
            if (submitBtn) {
                submitBtn.classList.add('loading');
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i> Assigning...';
                submitBtn.disabled = true;
            }
        });
    }
    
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