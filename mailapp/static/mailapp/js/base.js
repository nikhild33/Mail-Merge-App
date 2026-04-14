// base.js - Separate JavaScript file for Docu-Weave Base UI

// Handle logout confirmation
function handleLogout(event) {
    // Show confirmation dialog
    const confirmLogout = confirm('Are you sure you want to sign out?');
    
    if (!confirmLogout) {
        // Prevent form submission if user cancels
        event.preventDefault();
        return false;
    }
    
    // Allow form submission if user confirms
    return true;
}

// Initialize navigation interactions and console logging
document.addEventListener('DOMContentLoaded', function() {
    // Add smooth hover effects for nav items (performance optimized)
    const navLinks = document.querySelectorAll('.nav-links a, .logout-btn');
    
    navLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            // Just propagate - no extra processing needed
            // This maintains the original behavior while allowing future enhancements
        });
    });
    
    // Log initialization message (same as original)
    console.log('Velora Base UI · Elegance activated');
});

// Make handleLogout available globally for inline onclick/onsubmit handlers
window.handleLogout = handleLogout;