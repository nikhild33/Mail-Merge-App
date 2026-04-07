/* ===================================================
   OVERVIEW.JS — Admin Analytics
   =================================================== */

document.addEventListener('DOMContentLoaded', function () {

    /* ─────────────────────────────────────────────
       HELPERS
    ───────────────────────────────────────────── */
    function easeOut(t) { return 1 - Math.pow(1 - t, 3); }

    // Parse a pipe-delimited string into a trimmed array, drop empty entries
    function parseLabels(str) {
        return (str || '').split('|').map(s => s.trim()).filter(Boolean);
    }
    // Parse a comma-delimited string into a number array, drop NaN
    function parseNums(str) {
        return (str || '').split(',').map(s => parseInt(s.trim(), 10)).filter(n => !isNaN(n));
    }

    // Chart.js shared theme colours
    const PRIMARY        = 'rgba(126,107,86,0.80)';
    const PRIMARY_BORDER = 'rgba(126,107,86,1)';
    const PRIMARY_HOVER  = 'rgba(95,79,62,0.90)';
    const GRID_COLOR     = 'rgba(126,107,86,0.08)';
    const TICK_COLOR     = '#9C8B7A';

    // Common Chart.js defaults
    function baseBarOpts(horizontal) {
        return {
            indexAxis: horizontal ? 'y' : 'x',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: '#2C2620',
                    titleColor: '#FCFBF9',
                    bodyColor:  '#C7BCAE',
                    cornerRadius: 8,
                    padding: 10,
                }
            },
            scales: {
                x: {
                    grid:  { color: horizontal ? GRID_COLOR : 'transparent' },
                    ticks: {
                        color: TICK_COLOR,
                        font: { size: 11 },
                        // integers only — no 0.5 steps
                        stepSize: horizontal ? 1 : undefined,
                        precision: 0,
                        callback: function(val) {
                            return Number.isInteger(val) ? val : null;
                        }
                    },
                    border:{ color: 'transparent' }
                },
                y: {
                    grid:  { color: horizontal ? 'transparent' : GRID_COLOR },
                    ticks: {
                        color: TICK_COLOR,
                        font: { size: 11 },
                        // integers only — no 0.5 steps
                        stepSize: horizontal ? undefined : 1,
                        precision: 0,
                        callback: function(val) {
                            return Number.isInteger(val) ? val : null;
                        }
                    },
                    border:{ color: 'transparent' }
                }
            },
            animation: { duration: 600, easing: 'easeOutQuart' }
        };
    }

    /* ─────────────────────────────────────────────
       1. ANIMATED STAT COUNTERS
    ───────────────────────────────────────────── */
    document.querySelectorAll('.stat-value[data-count]').forEach(function (el) {
        const target = parseInt(el.getAttribute('data-count'), 10);
        if (isNaN(target) || target === 0) return;
        const steps = Math.ceil(700 / 16);
        let tick = 0;
        const timer = setInterval(function () {
            tick++;
            el.textContent = Math.round(easeOut(tick / steps) * target);
            if (tick >= steps) { el.textContent = target; clearInterval(timer); }
        }, 16);
    });

    /* ─────────────────────────────────────────────
       2. ACTIVITY BARS — user breakdown table
    ───────────────────────────────────────────── */
    function animateBars(context) {
        const root = context || document;
        const bars = root.querySelectorAll('.activity-bar[data-merges]');
        if (!bars.length) return;
        const maxV = Math.max(...Array.from(bars).map(b => parseInt(b.getAttribute('data-merges'), 10) || 0));
        if (maxV === 0) return;
        requestAnimationFrame(() => requestAnimationFrame(() => {
            bars.forEach(bar => {
                const v = parseInt(bar.getAttribute('data-merges'), 10) || 0;
                bar.style.width = Math.round((v / maxV) * 100) + '%';
            });
        }));
    }
    animateBars();

    /* ─────────────────────────────────────────────
       3. USER TABLE — search & filter
    ───────────────────────────────────────────── */
    const userSearchInput = document.getElementById('userSearchInput');
    const clearUserSearch = document.getElementById('clearUserSearch');
    const userTable       = document.getElementById('userTable');
    const noUserResults   = document.getElementById('noUserResults');
    const userSearchQuery = document.getElementById('userSearchQuery');
    const userRows        = document.querySelectorAll('.user-row');

    function filterUsers() {
        if (!userSearchInput) return;
        const q = userSearchInput.value.toLowerCase().trim();
        let vis = 0;
        userRows.forEach(row => {
            const match = (row.getAttribute('data-username') || '').includes(q);
            row.style.display = match ? '' : 'none';
            if (match) vis++;
        });
        if (clearUserSearch) clearUserSearch.style.display = q ? 'flex' : 'none';
        if (noUserResults && userTable) {
            if (q && vis === 0) {
                userTable.style.display = 'none';
                noUserResults.style.display = 'block';
                if (userSearchQuery) userSearchQuery.textContent = q;
            } else {
                userTable.style.display = '';
                noUserResults.style.display = 'none';
            }
        }
    }

    if (userSearchInput) userSearchInput.addEventListener('input', filterUsers);
    if (clearUserSearch) clearUserSearch.addEventListener('click', function () {
        userSearchInput.value = '';
        filterUsers();
        userSearchInput.focus();
    });

    /* ─────────────────────────────────────────────
       4. USER TABLE — sortable columns
    ───────────────────────────────────────────── */
    document.querySelectorAll('#userTable th.sortable').forEach(function (th) {
        th.addEventListener('click', function () {
            const tbody  = th.closest('table').querySelector('tbody');
            const col    = parseInt(th.getAttribute('data-col'), 10);
            const wasAsc = th.classList.contains('asc');

            document.querySelectorAll('#userTable th.sortable').forEach(h => h.classList.remove('asc', 'desc'));
            th.classList.add(wasAsc ? 'desc' : 'asc');
            const asc = !wasAsc;

            const rows = Array.from(tbody.querySelectorAll('tr.user-row'));
            rows.sort(function (a, b) {
                // col 3 = last-login timestamp, col 4 = joined timestamp
                if (col === 3) {
                    const ta = parseInt(a.getAttribute('data-last-login-ts') || '0', 10);
                    const tb = parseInt(b.getAttribute('data-last-login-ts') || '0', 10);
                    return asc ? ta - tb : tb - ta;
                }
                if (col === 4) {
                    const ta = parseInt(a.getAttribute('data-joined-ts') || '0', 10);
                    const tb = parseInt(b.getAttribute('data-joined-ts') || '0', 10);
                    return asc ? ta - tb : tb - ta;
                }
                const ca = a.cells[col] ? a.cells[col].textContent.trim() : '';
                const cb = b.cells[col] ? b.cells[col].textContent.trim() : '';
                if (col === 1 || col === 2) {
                    return asc ? (parseInt(ca)||0) - (parseInt(cb)||0) : (parseInt(cb)||0) - (parseInt(ca)||0);
                }
                return asc ? ca.localeCompare(cb) : cb.localeCompare(ca);
            });
            rows.forEach(r => tbody.appendChild(r));
            animateBars(tbody);
        });
    });

    /* ─────────────────────────────────────────────
       5. USER BREAKDOWN — view toggle (table ↔ chart)
    ───────────────────────────────────────────── */
    const userViewTable  = document.getElementById('userViewTable');
    const userViewChart  = document.getElementById('userViewChart');
    const userTableView  = document.getElementById('userTableView');
    const userChartView  = document.getElementById('userChartView');
    const userChartTabs  = document.getElementById('userChartTabs');
    const userSearchBox  = document.getElementById('userSearchBox');

    let userChartInstance = null;
    let userChartMode = 'merges'; // current sub-tab

    function buildUserChart(mode) {
        const dataEl  = document.getElementById('userChartData');
        if (!dataEl) return;
        const labels   = parseLabels(dataEl.getAttribute('data-labels'));
        const merges   = parseNums(dataEl.getAttribute('data-merges'));
        const templates= parseNums(dataEl.getAttribute('data-templates'));
        const data     = mode === 'merges' ? merges : templates;
        const label    = mode === 'merges' ? 'Merges' : 'Templates';

        if (userChartInstance) { userChartInstance.destroy(); userChartInstance = null; }

        const ctx = document.getElementById('userChart');
        if (!ctx) return;

        // Use horizontal bars when many users
        const horizontal = labels.length > 6;
        const opts = baseBarOpts(horizontal);
        // Constrain height
        ctx.parentElement.style.height = Math.max(260, labels.length * (horizontal ? 36 : 0)) + 'px';
        if (!horizontal) ctx.parentElement.style.height = '300px';

        userChartInstance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: label,
                    data: data,
                    backgroundColor: PRIMARY,
                    borderColor: PRIMARY_BORDER,
                    borderWidth: 1,
                    borderRadius: 6,
                    hoverBackgroundColor: PRIMARY_HOVER,
                }]
            },
            options: opts
        });
    }

    if (userViewTable && userViewChart) {
        userViewTable.addEventListener('click', function () {
            userViewTable.classList.add('active');
            userViewChart.classList.remove('active');
            userTableView.style.display = '';
            userChartView.style.display = 'none';
            if (userChartTabs) userChartTabs.style.display = 'none';
            if (userSearchBox) userSearchBox.style.display = '';
        });

        userViewChart.addEventListener('click', function () {
            userViewChart.classList.add('active');
            userViewTable.classList.remove('active');
            userTableView.style.display = 'none';
            userChartView.style.display = '';
            if (userChartTabs) userChartTabs.style.display = 'flex';
            if (userSearchBox) userSearchBox.style.display = 'none';
            buildUserChart(userChartMode);
        });
    }

    // Chart sub-tabs (Merges / Templates)
    document.querySelectorAll('[data-user-chart]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            document.querySelectorAll('[data-user-chart]').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            userChartMode = btn.getAttribute('data-user-chart');
            buildUserChart(userChartMode);
        });
    });

    /* ─────────────────────────────────────────────
       6. TEMPLATE USAGE — view toggle (table ↔ chart)
    ───────────────────────────────────────────── */
    const tmplViewTable = document.getElementById('tmplViewTable');
    const tmplViewChart = document.getElementById('tmplViewChart');
    const tmplTableView = document.getElementById('tmplTableView');
    const tmplChartView = document.getElementById('tmplChartView');

    let tmplChartInstance = null;

    function buildTemplateChart() {
        const dataEl = document.getElementById('tmplChartData');
        if (!dataEl) return;
        const labels = parseLabels(dataEl.getAttribute('data-labels'));
        const merges = parseNums(dataEl.getAttribute('data-merges'));

        if (tmplChartInstance) { tmplChartInstance.destroy(); tmplChartInstance = null; }

        const ctx = document.getElementById('templateChart');
        if (!ctx) return;

        // Horizontal bar for readability with long template names
        const opts = baseBarOpts(true);
        ctx.parentElement.style.height = Math.max(260, labels.length * 38) + 'px';

        // Gradient fill — left to right
        const gradient = ctx.getContext('2d').createLinearGradient(0, 0, ctx.offsetWidth || 400, 0);
        gradient.addColorStop(0, 'rgba(126,107,86,0.55)');
        gradient.addColorStop(1, 'rgba(126,107,86,0.90)');

        tmplChartInstance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Merges',
                    data: merges,
                    backgroundColor: gradient,
                    borderColor: PRIMARY_BORDER,
                    borderWidth: 1,
                    borderRadius: 5,
                    hoverBackgroundColor: PRIMARY_HOVER,
                }]
            },
            options: opts
        });
    }

    if (tmplViewTable && tmplViewChart) {
        tmplViewTable.addEventListener('click', function () {
            tmplViewTable.classList.add('active');
            tmplViewChart.classList.remove('active');
            tmplTableView.style.display = '';
            tmplChartView.style.display = 'none';
        });

        tmplViewChart.addEventListener('click', function () {
            tmplViewChart.classList.add('active');
            tmplViewTable.classList.remove('active');
            tmplTableView.style.display = 'none';
            tmplChartView.style.display = '';
            buildTemplateChart();
        });
    }

    /* ─────────────────────────────────────────────
       7. TEMPLATE TABLE — show more / less
    ───────────────────────────────────────────── */
    const tmplToggleBtn   = document.getElementById('tmplToggleBtn');
    const tmplToggleIcon  = document.getElementById('tmplToggleIcon');
    const tmplToggleLabel = document.getElementById('tmplToggleLabel');
    const extraRows       = document.querySelectorAll('.tmpl-row.tmpl-extra');

    if (tmplToggleBtn && extraRows.length) {
        let expanded = false;
        const hiddenCount = extraRows.length;

        tmplToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            extraRows.forEach(row => {
                row.classList.toggle('visible', expanded);
            });
            tmplToggleBtn.classList.toggle('expanded', expanded);
            if (tmplToggleLabel) {
                tmplToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more template' + (hiddenCount !== 1 ? 's' : '');
            }
        });
    }

    /* ─────────────────────────────────────────────
       8. STAT CARD FADE-IN (Intersection Observer)
    ───────────────────────────────────────────── */
    if ('IntersectionObserver' in window) {
        const cards = document.querySelectorAll('.stat-card[data-animate]');
        const obs = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.style.opacity = '1';
                    entry.target.style.transform = 'translateY(0)';
                    obs.unobserve(entry.target);
                }
            });
        }, { threshold: 0.1 });
        cards.forEach(function (card) {
            card.style.opacity = '0';
            card.style.transform = 'translateY(10px)';
            card.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
            obs.observe(card);
        });
    }

    console.log('Docu-Weave · Admin Overview initialised');
});