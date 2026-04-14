// merge_history_detail.js - Merge history detail functionality

document.addEventListener('DOMContentLoaded', function() {
    
    // ===== AUTO-DISMISS MESSAGES =====
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
        setTimeout(() => {
            if (message) {
                message.style.transition = 'opacity 0.3s ease';
                message.style.opacity = '0';
                setTimeout(() => {
                    if (message.parentNode) {
                        message.remove();
                    }
                }, 300);
            }
        }, 5000);
    });
    
    // ===== CONFIRM DELETE FOR ZIP FILES =====
    const deleteForms = document.querySelectorAll('.delete-form');
    deleteForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const fileName = this.getAttribute('data-file-name') || 'this file';
            const confirmMessage = `Delete "${fileName}" permanently? This action cannot be undone.`;
            if (!confirm(confirmMessage)) {
                e.preventDefault();
            }
        });
    });
    
    // ===== TOOLTIP FUNCTIONALITY (optional) =====
    const actionButtons = document.querySelectorAll('.action-icon, .action-btn');
    actionButtons.forEach(btn => {
        btn.addEventListener('mouseenter', function() {
            this.style.transition = 'all 0.2s ease';
        });
        
        // Optional: Add tooltip text for better UX
        const title = this.getAttribute('title');
        if (title) {
            btn.addEventListener('mouseleave', function() {
                // No action needed, just keeping consistency
            });
        }
    });
    
    // ===== ADD SUBTLE ANIMATION FOR ROW CLICKS (optional) =====
    const fileRows = document.querySelectorAll('.zip-file-row');
    fileRows.forEach(row => {
        row.addEventListener('click', function(e) {
            // Don't trigger if clicking on action buttons
            if (e.target.closest('.action-icon')) {
                return;
            }
            // Add a subtle highlight effect
            this.style.transition = 'background 0.2s ease';
            this.style.background = 'rgba(126, 107, 86, 0.04)';
            setTimeout(() => {
                this.style.background = '';
            }, 200);
        });
    });
    
    // ===== COPY FIELD VALUE FUNCTIONALITY (optional enhancement) =====
    const fieldValues = document.querySelectorAll('.field-value');
    fieldValues.forEach(field => {
        // Add click-to-copy for field values if not empty
        const value = field.textContent.trim();
        if (value && value !== '—' && value !== 'No field data available for this document.') {
            field.style.cursor = 'pointer';
            field.setAttribute('title', 'Click to copy');
            
            field.addEventListener('click', function() {
                const textToCopy = this.textContent.trim();
                navigator.clipboard.writeText(textToCopy).then(() => {
                    // Show temporary tooltip or feedback
                    const originalBg = this.style.backgroundColor;
                    this.style.backgroundColor = 'rgba(126, 107, 86, 0.1)';
                    setTimeout(() => {
                        this.style.backgroundColor = originalBg;
                    }, 200);
                }).catch(err => {
                    console.error('Could not copy text: ', err);
                });
            });
        }
    });
    
    // ===== KEYBOARD SHORTCUTS =====
    document.addEventListener('keydown', function(e) {
        // Press 'ESC' to go back to history (alternative to back button)
        if (e.key === 'Escape') {
            const backButton = document.querySelector('.back-arrow');
            if (backButton && backButton.href) {
                window.location.href = backButton.href;
            }
        }
        
        // Press '?' to show keyboard shortcuts (optional)
        if (e.key === '?' && e.shiftKey) {
            showKeyboardShortcuts();
        }
    });
    
    function showKeyboardShortcuts() {
        const shortcuts = document.createElement('div');
        shortcuts.className = 'keyboard-shortcuts';
        shortcuts.innerHTML = `
            <div class="shortcuts-content">
                <h3>Keyboard Shortcuts</h3>
                <ul>
                    <li><kbd>ESC</kbd> - Go back to history</li>
                    <li><kbd>Shift</kbd> + <kbd>?</kbd> - Show this menu</li>
                </ul>
                <button class="close-shortcuts">Close</button>
            </div>
        `;
        
        // Add styles for shortcuts modal
        const style = document.createElement('style');
        style.textContent = `
            .keyboard-shortcuts {
                position: fixed;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(0, 0, 0, 0.5);
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 10000;
            }
            .shortcuts-content {
                background: white;
                padding: 2rem;
                border-radius: 1rem;
                max-width: 400px;
                text-align: center;
            }
            .shortcuts-content h3 {
                margin-bottom: 1rem;
                color: #2C2620;
            }
            .shortcuts-content ul {
                list-style: none;
                padding: 0;
                margin-bottom: 1.5rem;
            }
            .shortcuts-content li {
                padding: 0.5rem;
                color: #5F5344;
            }
            .shortcuts-content kbd {
                background: #FCFBF9;
                border: 1px solid #E7E2DB;
                border-radius: 0.3rem;
                padding: 0.2rem 0.5rem;
                font-family: monospace;
                margin: 0 0.2rem;
            }
            .close-shortcuts {
                background: #7E6B56;
                color: white;
                border: none;
                padding: 0.5rem 1.5rem;
                border-radius: 2rem;
                cursor: pointer;
            }
            .close-shortcuts:hover {
                background: #6A5844;
            }
        `;
        document.head.appendChild(style);
        document.body.appendChild(shortcuts);
        
        shortcuts.querySelector('.close-shortcuts').addEventListener('click', () => {
            shortcuts.remove();
        });
        
        shortcuts.addEventListener('click', (e) => {
            if (e.target === shortcuts) {
                shortcuts.remove();
            }
        });
    }
});