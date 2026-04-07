// dashboard.js - Separate JavaScript file for Docu-Weave Dashboard

// Initialize dashboard interactions when DOM is fully loaded
document.addEventListener('DOMContentLoaded', function() {
    // Add subtle hover effect on cards
    const cards = document.querySelectorAll('.card');
    
    cards.forEach(card => {
        // Add mouseenter event for hover effect
        card.addEventListener('mouseenter', () => {
            card.style.transition = 'all 0.25s ease';
        });
        
        // Optional: Add mouseleave event for smooth return
        card.addEventListener('mouseleave', () => {
            // No additional styling needed - CSS handles the return
        });
    });
    
    // Log dashboard initialization (same as original)
    console.log('Docu-Weave Dashboard — Elegance activated');
});

// Optional: Export any functions that might be needed globally
window.dashboardInitialized = true;