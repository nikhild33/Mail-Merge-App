// login.js - Separate JavaScript file for TH & Co Login page

// Function to switch between User and Admin roles
function setRole(role) {
    // Get the hidden role input field
    const roleInput = document.getElementById('roleInput');
    if (roleInput) {
        roleInput.value = role;
    }

    // Get both toggle buttons
    const btnUser = document.getElementById('btnUser');
    const btnAdmin = document.getElementById('btnAdmin');

    // Apply active classes to buttons based on selected role
    if (btnUser) {
        if (role === 'user') {
            btnUser.classList.add('active-user');
        } else {
            btnUser.classList.remove('active-user');
        }
    }

    if (btnAdmin) {
        if (role === 'admin') {
            btnAdmin.classList.add('active-admin');
        } else {
            btnAdmin.classList.remove('active-admin');
        }
    }

    // Update the login title based on role
    const loginTitle = document.getElementById('loginTitle');
    if (loginTitle) {
        loginTitle.textContent = role === 'admin' ? 'Admin Portal' : 'Welcome Back';
    }
}

// Initialize the page when DOM is fully loaded
document.addEventListener('DOMContentLoaded', function() {
    // Get the selected role from Django (passed via window object)
    let selectedRole = window.selectedRole || 'user';
    
    // Set the initial role
    setRole(selectedRole);

    // Add form submission handler to show loading state
    const loginForm = document.getElementById('loginForm');
    if (loginForm) {
        loginForm.addEventListener('submit', function() {
            const submitBtn = document.getElementById('submitBtn');
            if (submitBtn) {
                submitBtn.innerText = "Logging in...";
                submitBtn.disabled = true;
            }
        });
    }
});

// Make setRole available globally for onclick handlers
window.setRole = setRole;