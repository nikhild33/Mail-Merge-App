// edit_presets.js - Edit presets functionality

// ===== GLOBAL VARIABLES =====
let activeEditId = null;

// ===== CORE PRESET FUNCTIONS =====

function editPreset(presetId) {
    // Close any other open edit mode
    if (activeEditId && activeEditId !== presetId) {
        cancelEdit(activeEditId);
    }
    
    const presetItem = document.getElementById(`preset-${presetId}`);
    const editInput = document.getElementById(`edit-input-${presetId}`);
    
    presetItem.classList.add('edit-mode');
    editInput.focus();
    editInput.select();
    activeEditId = presetId;
    
    // Handle Enter key to save
    const handleEnter = function(e) {
        if (e.key === 'Enter') {
            e.preventDefault();
            savePreset(presetId);
            editInput.removeEventListener('keypress', handleEnter);
        }
    };
    editInput.addEventListener('keypress', handleEnter);
}

function cancelEdit(presetId) {
    const presetItem = document.getElementById(`preset-${presetId}`);
    const editInput = document.getElementById(`edit-input-${presetId}`);
    const originalValueSpan = document.getElementById(`value-${presetId}`);
    
    // Reset input value to original
    editInput.value = originalValueSpan.textContent;
    
    // Remove edit mode
    presetItem.classList.remove('edit-mode');
    
    if (activeEditId === presetId) {
        activeEditId = null;
    }
}

function savePreset(presetId) {
    const editInput = document.getElementById(`edit-input-${presetId}`);
    const newValue = editInput.value.trim();
    const originalValueSpan = document.getElementById(`value-${presetId}`);
    const originalValue = originalValueSpan.textContent;
    
    if (newValue === '') {
        showTemporaryMessage('Preset value cannot be empty.', 'error');
        return;
    }
    
    if (newValue === originalValue) {
        cancelEdit(presetId);
        return;
    }
    
    // Show loading state on save button
    const saveBtn = document.getElementById(`save-btn-${presetId}`);
    const originalHtml = saveBtn.innerHTML;
    saveBtn.innerHTML = '<i class="fas fa-spinner fa-pulse"></i>';
    saveBtn.disabled = true;
    
    // Get CSRF token from cookie
    const csrfToken = getCookie('csrftoken');
    
    // Send AJAX request to update preset
    fetch(`/preset/update/${presetId}/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': csrfToken
        },
        body: `value=${encodeURIComponent(newValue)}`
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Update the displayed value
            originalValueSpan.textContent = newValue;
            editInput.value = newValue;
            
            // Add animation flash
            const presetItem = document.getElementById(`preset-${presetId}`);
            presetItem.classList.add('updated');
            setTimeout(() => {
                presetItem.classList.remove('updated');
            }, 500);
            
            // Exit edit mode
            cancelEdit(presetId);
            
            // Show success message
            showTemporaryMessage('Preset updated successfully!', 'success');
        } else {
            showTemporaryMessage(data.error || 'Failed to update preset.', 'error');
            cancelEdit(presetId);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showTemporaryMessage('An error occurred. Please try again.', 'error');
        cancelEdit(presetId);
    })
    .finally(() => {
        saveBtn.innerHTML = originalHtml;
        saveBtn.disabled = false;
    });
}

// ===== HELPER FUNCTIONS =====

function showTemporaryMessage(message, type) {
    // Check if there's already a message container
    let messagesContainer = document.querySelector('.messages-container');
    if (!messagesContainer) {
        const presetsList = document.querySelector('.presets-list');
        if (presetsList && presetsList.parentNode) {
            messagesContainer = document.createElement('div');
            messagesContainer.className = 'messages-container';
            presetsList.parentNode.insertBefore(messagesContainer, presetsList);
        } else {
            // Fallback: create container at the top of edit-presets-container
            const container = document.querySelector('.edit-presets-container');
            if (container) {
                messagesContainer = document.createElement('div');
                messagesContainer.className = 'messages-container';
                const headerSection = container.querySelector('.header-section');
                if (headerSection) {
                    headerSection.insertAdjacentElement('afterend', messagesContainer);
                } else {
                    container.insertBefore(messagesContainer, container.firstChild);
                }
            }
        }
    }
    
    if (!messagesContainer) return;
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type === 'success' ? 'success' : 'error'}`;
    const icon = type === 'success' ? 'fa-check-circle' : 'fa-exclamation-circle';
    alertDiv.innerHTML = `
        <i class="fas ${icon}"></i>
        ${message}
        <button type="button" class="alert-close" onclick="this.parentElement.remove()">×</button>
    `;
    
    messagesContainer.appendChild(alertDiv);
    
    // Auto-remove after 3 seconds
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.style.opacity = '0';
            alertDiv.style.transform = 'translateX(-10px)';
            alertDiv.style.transition = 'all 0.3s ease';
            setTimeout(() => {
                if (alertDiv.parentNode) alertDiv.remove();
            }, 300);
        }
    }, 3000);
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// ===== INITIALIZATION =====

document.addEventListener('DOMContentLoaded', function() {
    // Auto-hide messages after 4 seconds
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
    
    // Handle Escape key to cancel edit
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && activeEditId) {
            cancelEdit(activeEditId);
        }
    });
    
    // Add keypress handler for Enter key in edit inputs (for any dynamically added inputs)
    const setupInputHandlers = function() {
        const editInputs = document.querySelectorAll('.preset-edit-input');
        editInputs.forEach(input => {
            // Remove existing listeners to avoid duplicates
            if (input.hasAttribute('data-listener-set')) return;
            input.setAttribute('data-listener-set', 'true');
            
            input.addEventListener('keypress', function(e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    const presetId = this.id.replace('edit-input-', '');
                    savePreset(presetId);
                }
            });
            
            input.addEventListener('keydown', function(e) {
                if (e.key === 'Escape') {
                    e.preventDefault();
                    const presetId = this.id.replace('edit-input-', '');
                    cancelEdit(presetId);
                }
            });
        });
    };
    
    setupInputHandlers();
    
    // Also watch for dynamically added presets (if any)
    const observer = new MutationObserver(function(mutations) {
        mutations.forEach(function(mutation) {
            if (mutation.addedNodes.length) {
                setupInputHandlers();
            }
        });
    });
    
    const presetsList = document.querySelector('.presets-list');
    if (presetsList) {
        observer.observe(presetsList, { childList: true, subtree: true });
    }
});