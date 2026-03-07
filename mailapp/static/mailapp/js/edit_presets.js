// edit_presets.js - Edit presets functionality

// ===== EDIT PRESET FUNCTIONS =====

function editPreset(presetId) {
    document.getElementById(`value-${presetId}`).classList.add('editing');
    document.getElementById(`edit-input-${presetId}`).classList.add('active');
    document.getElementById(`edit-btn-${presetId}`).style.display = 'none';
    document.getElementById(`save-btn-${presetId}`).classList.add('active');
    document.getElementById(`cancel-btn-${presetId}`).classList.add('active');
    document.getElementById(`edit-input-${presetId}`).focus();
}

function cancelEdit(presetId) {
    document.getElementById(`value-${presetId}`).classList.remove('editing');
    document.getElementById(`edit-input-${presetId}`).classList.remove('active');
    document.getElementById(`edit-btn-${presetId}`).style.display = 'flex';
    document.getElementById(`save-btn-${presetId}`).classList.remove('active');
    document.getElementById(`cancel-btn-${presetId}`).classList.remove('active');
    
    const originalValue = document.getElementById(`value-${presetId}`).textContent;
    document.getElementById(`edit-input-${presetId}`).value = originalValue;
}

function savePreset(presetId) {
    const newValue = document.getElementById(`edit-input-${presetId}`).value.trim();
    
    if (!newValue) {
        alert('Please enter a value');
        return;
    }
    
    // Show loading state
    const saveBtn = document.getElementById(`save-btn-${presetId}`);
    const originalHtml = saveBtn.innerHTML;
    saveBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
    saveBtn.disabled = true;
    
    // Get CSRF token from the page
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    
    fetch(`/preset/update/${presetId}/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': csrfToken
        },
        body: `preset_value=${encodeURIComponent(newValue)}`
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            document.getElementById(`value-${presetId}`).textContent = newValue;
            cancelEdit(presetId);
            
            // Show success message
            showNotification('Preset updated successfully', 'success');
        } else {
            alert('Error updating preset: ' + (data.error || 'Unknown error'));
        }
    })
    .catch(error => {
        alert('Error updating preset');
        console.error(error);
    })
    .finally(() => {
        saveBtn.innerHTML = originalHtml;
        saveBtn.disabled = false;
    });
}

// ===== NOTIFICATION FUNCTION =====

function showNotification(message, type = 'success') {
    // Remove existing notification
    const existingNotification = document.querySelector('.notification');
    if (existingNotification) existingNotification.remove();
    
    // Create notification
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <i class="fas ${type === 'success' ? 'fa-check-circle' : 'fa-exclamation-circle'}"></i>
        <span>${message}</span>
    `;
    
    document.body.appendChild(notification);
    
    // Auto remove after 3 seconds
    setTimeout(() => {
        notification.style.animation = 'fadeOut 0.3s ease forwards';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// ===== INITIALIZATION =====

document.addEventListener('DOMContentLoaded', function() {
    
    // Auto-dismiss messages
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
    
    // Add keypress handler for Enter key in edit inputs
    const editInputs = document.querySelectorAll('.preset-edit-input');
    editInputs.forEach(input => {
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
    
    // Add styles for notifications
    const style = document.createElement('style');
    style.textContent = `
        .notification {
            position: fixed;
            top: 100px;
            right: 30px;
            padding: 14px 22px;
            border-radius: 12px;
            background: white;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.2);
            display: flex;
            align-items: center;
            gap: 12px;
            z-index: 10000;
            animation: slideInRight 0.3s ease;
            border-left: 4px solid;
        }
        
        .notification-success {
            border-left-color: #10b981;
        }
        
        .notification-success i {
            color: #10b981;
        }
        
        .notification-error {
            border-left-color: #ef4444;
        }
        
        .notification-error i {
            color: #ef4444;
        }
        
        .notification i {
            font-size: 20px;
        }
        
        .notification span {
            color: #1e293b;
            font-size: 14px;
            font-weight: 500;
        }
        
        @keyframes slideInRight {
            from {
                opacity: 0;
                transform: translateX(30px);
            }
            to {
                opacity: 1;
                transform: translateX(0);
            }
        }
        
        @keyframes fadeOut {
            from {
                opacity: 1;
                transform: translateX(0);
            }
            to {
                opacity: 0;
                transform: translateX(30px);
            }
        }
    `;
    document.head.appendChild(style);
});