// existing_templates.js - Simple delete confirmation

let deleteUrl = "";

// Open delete confirmation popup
function openDeletePopup(url) {
    deleteUrl = url;
    document.getElementById("deletePopup").style.display = "flex";
}

// Close delete confirmation popup
function closeDeletePopup() {
    document.getElementById("deletePopup").style.display = "none";
    deleteUrl = "";
}

// Confirm and execute delete
function confirmDelete() {
    if (deleteUrl) {
        window.location.href = deleteUrl;
    }
}

// Close popup when clicking outside
window.addEventListener('click', function(e) {
    const popup = document.getElementById("deletePopup");
    if (e.target === popup) {
        closeDeletePopup();
    }
});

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


