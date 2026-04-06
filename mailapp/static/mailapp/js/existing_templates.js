
// Filter functions
document.addEventListener('DOMContentLoaded', function() {
    const categoryFilter = document.getElementById('categoryFilter');
    const sortFilter = document.getElementById('sortBy');
    const clearFiltersBtn = document.querySelector('.clear-filters');
    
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
    
    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener('click', function(e) {
            e.preventDefault();
            window.location.href = window.location.pathname;
        });
    }
});


document.addEventListener('DOMContentLoaded', function() {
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
});

