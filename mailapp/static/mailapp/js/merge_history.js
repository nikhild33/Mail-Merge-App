// merge_history.js - Filters + Preview Modal for merge history

document.addEventListener('DOMContentLoaded', function () {

    // =========================================================
    // REAL-TIME FILTERS
    // =========================================================

    const fileNameInput    = document.getElementById('fileNameSearch');
    const fieldSelect      = document.getElementById('fieldSelect');
    const valueInput       = document.getElementById('valueInput');
    const tableBody        = document.getElementById('tableBody');
    const noResultsMsg     = document.getElementById('noSearchResults');
    const visibleCountSpan = document.getElementById('visibleCount');
    const filterResults    = document.getElementById('filterResults');
    const clearFileName    = document.getElementById('clearFileName');
    const clearValue       = document.getElementById('clearValue');
    const clearAllBtn      = document.getElementById('clearAllFilters');
    const applyBtn         = document.getElementById('applyFilters');

    if (tableBody) {
        const fileRows   = document.querySelectorAll('.file-row');
        const totalFiles = fileRows.length;

        function updateResultsCount(visibleCount) {
            if (visibleCountSpan) {
                visibleCountSpan.textContent = visibleCount;
            }
            if (filterResults) {
                if (visibleCount === totalFiles) {
                    filterResults.textContent = 'Showing all files';
                    filterResults.className   = 'filter-results';
                } else {
                    filterResults.textContent = `Showing ${visibleCount} of ${totalFiles} files`;
                    filterResults.className   = 'filter-results active';
                }
            }
        }

        function filterFiles() {
            // Client-side filter using data-filename (set on each <tr>)
            const fileNameTerm = fileNameInput ? fileNameInput.value.trim().toLowerCase() : '';
            let visibleCount = 0;

            fileRows.forEach(row => {
                // data-filename and data-template are set in the template
                const fileName     = (row.dataset.filename || '').toLowerCase();
                const templateName = (row.dataset.template || '').toLowerCase();
                const match        = fileNameTerm === '' ||
                                     fileName.includes(fileNameTerm) ||
                                     templateName.includes(fileNameTerm);

                row.style.display = match ? '' : 'none';
                if (match) visibleCount++;
            });

            updateResultsCount(visibleCount);

            if (noResultsMsg) {
                const hasQuery = fileNameInput && fileNameInput.value.trim() !== '';
                noResultsMsg.style.display =
                    (visibleCount === 0 && totalFiles > 0 && hasQuery)
                        ? 'block' : 'none';
                // Also show all server-rendered rows when input is blank
                // (server may have filtered them via file_search URL param)
                if (!hasQuery) {
                    fileRows.forEach(row => { row.style.display = ''; });
                }
            }

            if (clearFileName) {
                clearFileName.style.display =
                    (fileNameInput && fileNameInput.value.trim()) ? 'flex' : 'none';
            }
        }

        function applyAllFilters() {
            const params = new URLSearchParams(window.location.search);

            const fileName = fileNameInput ? fileNameInput.value.trim() : '';
            const field    = fieldSelect   ? fieldSelect.value           : '';
            const value    = valueInput    ? valueInput.value.trim()     : '';

            // file_search goes to the server — view uses file__icontains
            fileName ? params.set('file_search',  fileName) : params.delete('file_search');
            field    ? params.set('search_field', field)    : params.delete('search_field');
            value    ? params.set('search_value', value)    : params.delete('search_value');

            window.location.href = window.location.pathname + '?' + params.toString();
        }

        // File name: pure client-side filter — no page reload while typing.
        // The server-side file_search is only used on initial load (pre-filled value).
        // Clearing the input silently removes the URL param so a refresh shows all docs.
        if (fileNameInput) {
            fileNameInput.addEventListener('input', function () {
                // Live filter rows instantly — no reload, cursor stays in place
                filterFiles();
                // Keep URL in sync silently so refresh/bookmarks work correctly
                const params = new URLSearchParams(window.location.search);
                if (this.value.trim()) {
                    params.set('file_search', this.value.trim());
                } else {
                    params.delete('file_search');
                }
                window.history.replaceState({}, '', window.location.pathname + '?' + params.toString());
            });
            fileNameInput.addEventListener('keydown', function (e) {
                if (e.key === 'Escape') {
                    this.value = '';
                    filterFiles();
                    const params = new URLSearchParams(window.location.search);
                    params.delete('file_search');
                    window.history.replaceState({}, '', window.location.pathname + '?' + params.toString());
                }
            });
        }

        // Field select: reload with filter
        if (fieldSelect) {
            fieldSelect.addEventListener('change', function () {
                // Always apply when field changes — value may already be typed
                applyAllFilters();
            });
        }

        // Value input: only reload on Enter key or Search button click.
        // Debounced auto-reload is removed to prevent cursor loss on every keystroke.
        if (valueInput) {
            valueInput.addEventListener('keydown', function (e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    applyAllFilters();
                }
                if (e.key === 'Escape') this.value = '';
            });
        }

        // Clear filename
        if (clearFileName) {
            clearFileName.addEventListener('click', function () {
                if (fileNameInput) {
                    fileNameInput.value = '';
                    filterFiles();
                    fileNameInput.focus();
                    const params = new URLSearchParams(window.location.search);
                    params.delete('file_search');
                    window.history.replaceState({}, '', window.location.pathname + '?' + params.toString());
                }
            });
        }

        // Clear value
        if (clearValue) {
            clearValue.addEventListener('click', function () {
                if (valueInput) {
                    valueInput.value = '';
                    const params = new URLSearchParams(window.location.search);
                    params.delete('search_value');
                    window.location.href = window.location.pathname + '?' + params.toString();
                }
            });
        }

        // Clear all
        if (clearAllBtn) {
            clearAllBtn.addEventListener('click', function () {
                if (fileNameInput) fileNameInput.value = '';
                if (fieldSelect)   fieldSelect.value   = '';
                if (valueInput)    valueInput.value    = '';

                const templateParam = new URLSearchParams(window.location.search).get('template');
                window.location.href = window.location.pathname +
                    (templateParam ? '?template=' + templateParam : '');
            });
        }

        // Apply button
        if (applyBtn) {
            applyBtn.addEventListener('click', applyAllFilters);
        }

        // Run on load for pre-filled values
        filterFiles();
    }


    // =========================================================
    // AUTO-DISMISS MESSAGES
    // =========================================================

    document.querySelectorAll('.alert').forEach(msg => {
        setTimeout(() => {
            msg.style.transition = 'opacity 0.3s ease';
            msg.style.opacity    = '0';
            setTimeout(() => { if (msg.parentNode) msg.remove(); }, 300);
        }, 5000);
    });


    // =========================================================
    // PREVIEW MODAL
    // =========================================================

    const modal          = document.getElementById('previewModal');
    const frame          = document.getElementById('previewFrame');
    const modalTitle     = document.getElementById('previewModalTitle');
    const loadingSpinner = document.getElementById('previewLoading');

    function openPreview(url, filename) {
        if (!modal || !frame) return;

        if (modalTitle)     modalTitle.textContent       = filename || 'Document Preview';
        if (loadingSpinner) loadingSpinner.style.display = 'flex';
        frame.style.display = 'none';
        frame.src = '';

        modal.classList.add('active');
        document.body.style.overflow = 'hidden';

        frame.src = url;
    }

    // Use event delegation — reads url/name from data attributes on the button
    // This avoids the Django/JS single-quote clash in inline onclick
    document.addEventListener('click', function (e) {
        const btn = e.target.closest('.preview-btn');
        if (btn) {
            const url      = btn.dataset.previewUrl;
            const filename = btn.dataset.previewName;
            openPreview(url, filename);
        }
    });

    if (frame) {
        frame.addEventListener('load', function () {
            if (loadingSpinner) loadingSpinner.style.display = 'none';
            frame.style.display = 'block';
        });
    }

    window.closePreview = function () {
        if (!modal) return;
        modal.classList.remove('active');
        document.body.style.overflow = '';
        setTimeout(() => { if (frame) frame.src = ''; }, 200);
    };

    if (modal) {
        modal.addEventListener('click', function (e) {
            if (e.target === modal) closePreview();
        });
    }

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && modal && modal.classList.contains('active')) {
            closePreview();
        }
    });

});