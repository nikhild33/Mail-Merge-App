// existing_templates.js - Separate JavaScript file for Templates Library page

document.addEventListener('DOMContentLoaded', function() {

    // ===== FILTER FUNCTIONS =====
    const categoryFilter = document.getElementById('categoryFilter');
    const sortFilter = document.getElementById('sortBy');
    const clearFiltersBtn = document.querySelector('.clear-filters');
    
    // Handle category filter change
    if (categoryFilter) {
        categoryFilter.addEventListener('change', function() {
            const category = this.value;
            const sort = sortFilter ? sortFilter.value : '';
            
            let url = window.location.pathname + '?';
            if (category) url += 'category=' + encodeURIComponent(category) + '&';
            if (sort) url += 'sort=' + encodeURIComponent(sort) + '&';
            url = url.replace(/[?&]$/, '');
            window.location.href = url;
        });
    }
    
    // Handle sort filter change
    if (sortFilter) {
        sortFilter.addEventListener('change', function() {
            const category = categoryFilter ? categoryFilter.value : '';
            const sort = this.value;
            
            let url = window.location.pathname + '?';
            if (category) url += 'category=' + encodeURIComponent(category) + '&';
            if (sort) url += 'sort=' + encodeURIComponent(sort) + '&';
            url = url.replace(/[?&]$/, '');
            window.location.href = url;
        });
    }
    
    // Handle clear filters button
    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener('click', function(e) {
            e.preventDefault();
            window.location.href = window.location.pathname;
        });
    }

    // ===== LIVE SEARCH FUNCTIONALITY =====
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

        // Show/hide no results message
        if (query.length > 0 && visibleCount === 0 && cards.length > 0) {
            if (initialEmptyState) {
                initialEmptyState.style.display = 'none';
            }
            if (noSearchResults) {
                noSearchResults.style.display = 'block';
                if (searchQuerySpan) {
                    searchQuerySpan.textContent = query;
                }
            }
        } else {
            if (noSearchResults) {
                noSearchResults.style.display = 'none';
            }
            
            // If no templates at all (from Django empty state), keep it as is
            if (cards.length === 0 && initialEmptyState) {
                initialEmptyState.style.display = 'block';
            }
        }
    }

    if (searchInput) {
        searchInput.addEventListener('keyup', updateSearchResults);
    }

    // Clear search button functionality
    if (clearSearchBtn) {
        clearSearchBtn.addEventListener('click', function() {
            if (searchInput) {
                searchInput.value = '';
                updateSearchResults();
                searchInput.focus();
            }
        });
    }

    // ===== AUTO-HIDE MESSAGES =====
    const messages = document.querySelectorAll('.alert');
    messages.forEach(message => {
        setTimeout(() => {
            message.style.opacity = '0';
            message.style.transform = 'translateX(-10px)';
            message.style.transition = 'all 0.3s ease';
            setTimeout(() => {
                if (message.parentNode) message.remove();
            }, 300);
        }, 4000);
    });

    // ===== DELETE CONFIRMATION WITH TEMPLATE NAME =====
    const deleteForms = document.querySelectorAll('.delete-template-form');
    deleteForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const templateName = this.dataset.templateName || 'this template';
            const confirmMessage = `Delete "${templateName}"? This action cannot be undone.`;
            if (!confirm(confirmMessage)) {
                e.preventDefault();
            }
        });
    });
});