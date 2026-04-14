/* ===================================================
   OVERVIEW.JS — Admin Analytics  |  Docu-Weave
   Professional chart suite: gradient bars, doughnut,
   smooth counters, intersection-driven animations.
   =================================================== */

document.addEventListener('DOMContentLoaded', function () {

    /* ─────────────────────────────────────────────
       DESIGN TOKENS
    ───────────────────────────────────────────── */
    const PALETTE = {
        ink1:        '#4A3728',
        ink2:        '#7E6B56',
        ink3:        '#A08B73',
        ink4:        '#C4AD96',
        accent:      '#2C5F8A',
        success:     '#2D7D5A',
        danger:      '#C0392B',
        text:        '#5C4A38',
        textMuted:   '#9C8B7A',
        gridLine:    'rgba(74,55,40,0.06)',
    };

    /* ─────────────────────────────────────────────
       HELPERS
    ───────────────────────────────────────────── */
    function easeOut(t)  { return 1 - Math.pow(1 - t, 3); }
    function parseLabels(str) {
        return (str || '').split('|').map(s => s.trim()).filter(Boolean);
    }
    function parseNums(str) {
        return (str || '').split(',').map(s => parseInt(s.trim(), 10)).filter(n => !isNaN(n));
    }

    /* ─────────────────────────────────────────────
       GLOBAL CHART.JS DEFAULTS
    ───────────────────────────────────────────── */
    Chart.defaults.font.family = "'Segoe UI', Calibri, Arial, sans-serif";
    Chart.defaults.color       = PALETTE.textMuted;

    const TOOLTIP_STYLE = {
        backgroundColor:  '#2C2010',
        titleColor:       '#FDF8F2',
        bodyColor:        '#C7BCAE',
        borderColor:      'rgba(255,255,255,0.08)',
        borderWidth:      1,
        cornerRadius:     10,
        padding:          12,
        boxPadding:       4,
        titleFont:        { size: 12, weight: '600' },
        bodyFont:         { size: 12 },
        displayColors:    false,
    };

    function horizontalBarOpts() {
        return {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: { ...TOOLTIP_STYLE }
            },
            scales: {
                x: {
                    grid:  { color: PALETTE.gridLine, drawBorder: false },
                    ticks: {
                        color: PALETTE.textMuted, font: { size: 11 },
                        precision: 0,
                        callback: v => Number.isInteger(v) ? v : null,
                    },
                    border: { color: 'transparent' }
                },
                y: {
                    grid:  { display: false },
                    ticks: { color: PALETTE.text, font: { size: 11, weight: '500' } },
                    border: { color: 'transparent' }
                }
            },
            animation: { duration: 700, easing: 'easeOutQuart' },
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
       5. USER BREAKDOWN — view toggle + CLASSY CHART
    ───────────────────────────────────────────── */
    const userViewTable  = document.getElementById('userViewTable');
    const userViewChart  = document.getElementById('userViewChart');
    const userTableView  = document.getElementById('userTableView');
    const userChartView  = document.getElementById('userChartView');
    const userChartTabs  = document.getElementById('userChartTabs');
    const userSearchBox  = document.getElementById('userSearchBox');
    let userChartInstance = null;
    let userChartMode     = 'merges';

    function buildUserChart(mode) {
        const dataEl   = document.getElementById('userChartData');
        if (!dataEl) return;
        const labels   = parseLabels(dataEl.getAttribute('data-labels'));
        const merges   = parseNums(dataEl.getAttribute('data-merges'));
        const templates= parseNums(dataEl.getAttribute('data-templates'));
        const data     = mode === 'merges' ? merges : templates;
        const labelStr = mode === 'merges' ? 'Merges' : 'Templates Assigned';

        if (userChartInstance) { userChartInstance.destroy(); userChartInstance = null; }
        const canvas = document.getElementById('userChart');
        if (!canvas) return;

        canvas.parentElement.style.height = Math.max(280, labels.length * 44) + 'px';

        const maxVal = Math.max(...data, 1);
        const bgColors = data.map(v => {
            const ratio = v / maxVal;
            if (ratio >= 0.8) return 'rgba(74,55,40,0.90)';
            if (ratio >= 0.5) return 'rgba(104,82,62,0.80)';
            if (ratio >= 0.25) return 'rgba(126,107,86,0.70)';
            return 'rgba(160,139,115,0.60)';
        });

        const opts = horizontalBarOpts();
        opts.plugins.tooltip.callbacks = {
            label: ctx => '  ' + labelStr + ': ' + ctx.parsed.x + ' '
        };

        userChartInstance = new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: labelStr,
                    data,
                    backgroundColor: bgColors,
                    borderColor:     'transparent',
                    borderRadius:    { topRight: 6, bottomRight: 6 },
                    borderSkipped:   'left',
                    barThickness:    22,
                }]
            },
            options: opts,
            plugins: [{
                id: 'userBarLabels',
                afterDatasetDraw(chart) {
                    const { ctx: c } = chart;
                    chart.getDatasetMeta(0).data.forEach((bar, i) => {
                        const val = data[i];
                        if (!val || bar.x - bar.base < 30) return;
                        c.save();
                        c.fillStyle    = '#FFFFFF';
                        c.font         = 'bold 11px "Segoe UI", Calibri, Arial';
                        c.textAlign    = 'right';
                        c.textBaseline = 'middle';
                        c.fillText(val, bar.x - 8, bar.y);
                        c.restore();
                    });
                }
            }]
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
    document.querySelectorAll('[data-user-chart]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            document.querySelectorAll('[data-user-chart]').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            userChartMode = btn.getAttribute('data-user-chart');
            buildUserChart(userChartMode);
        });
    });

    /* ─────────────────────────────────────────────
       6. TEMPLATE USAGE — view toggle + CLASSY CHART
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
        const canvas = document.getElementById('templateChart');
        if (!canvas) return;

        canvas.parentElement.style.height = Math.max(300, labels.length * 48) + 'px';

        const maxVal = Math.max(...merges, 1);
        const bgColors = merges.map((v, i) => {
            if (i === 0) return 'rgba(44,95,138,0.88)';
            if (i === 1) return 'rgba(74,55,40,0.85)';
            if (i === 2) return 'rgba(104,82,62,0.80)';
            const ratio = v / maxVal;
            return 'rgba(126,107,86,' + (0.45 + ratio * 0.35) + ')';
        });

        const opts = horizontalBarOpts();
        opts.plugins.tooltip.callbacks = {
            label: ctx => '  Merges: ' + ctx.parsed.x + ' '
        };

        tmplChartInstance = new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Merges',
                    data: merges,
                    backgroundColor: bgColors,
                    borderColor:     'transparent',
                    borderRadius:    { topRight: 7, bottomRight: 7 },
                    borderSkipped:   'left',
                    barThickness:    24,
                }]
            },
            options: opts,
            plugins: [{
                id: 'tmplBarLabels',
                afterDatasetDraw(chart) {
                    const { ctx: c } = chart;
                    chart.getDatasetMeta(0).data.forEach((bar, i) => {
                        const val = merges[i];
                        if (!val || bar.x - bar.base < 30) return;
                        c.save();
                        c.fillStyle    = '#FFFFFF';
                        c.font         = 'bold 11px "Segoe UI", Calibri, Arial';
                        c.textAlign    = 'right';
                        c.textBaseline = 'middle';
                        c.fillText(val, bar.x - 8, bar.y);
                        c.restore();
                    });
                }
            }]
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
    const tmplToggleLabel = document.getElementById('tmplToggleLabel');
    const extraRows       = document.querySelectorAll('.tmpl-row.tmpl-extra');
    if (tmplToggleBtn && extraRows.length) {
        let expanded = false;
        const hiddenCount = extraRows.length;
        tmplToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            extraRows.forEach(row => row.classList.toggle('visible', expanded));
            tmplToggleBtn.classList.toggle('expanded', expanded);
            if (tmplToggleLabel) {
                tmplToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more template' + (hiddenCount !== 1 ? 's' : '');
            }
        });
    }

    /* ─────────────────────────────────────────────
       8. EMAIL DELIVERY — DOUGHNUT CHART
    ───────────────────────────────────────────── */
    function buildEmailDonut() {
        const dataEl = document.getElementById('emailDonutData');
        const canvas = document.getElementById('emailDonutChart');
        if (!dataEl || !canvas) return;
        const success = parseInt(dataEl.getAttribute('data-success'), 10) || 0;
        const fail    = parseInt(dataEl.getAttribute('data-fail'), 10) || 0;
        if (success + fail === 0) return;
        const successRate = Math.round((success / (success + fail)) * 100);

        new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: ['Delivered', 'Failed'],
                datasets: [{
                    data: [success, fail],
                    backgroundColor: ['rgba(45,125,90,0.88)', 'rgba(192,57,43,0.82)'],
                    borderColor:     ['rgba(45,125,90,1)',    'rgba(192,57,43,1)'],
                    borderWidth: 2,
                    hoverOffset: 6,
                    borderRadius: 4,
                }]
            },
            options: {
                responsive:          true,
                maintainAspectRatio: true,
                cutout:              '70%',
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: '#2C2010',
                        titleColor:      '#FDF8F2',
                        bodyColor:       '#C7BCAE',
                        cornerRadius:    10,
                        padding:         12,
                        displayColors:   true,
                        boxPadding:      4,
                        callbacks: {
                            label: ctx => {
                                const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                                const pct   = total ? Math.round((ctx.parsed / total) * 100) : 0;
                                return '  ' + ctx.label + ': ' + ctx.parsed + ' (' + pct + '%)';
                            }
                        }
                    }
                },
                animation: { animateRotate: true, duration: 900, easing: 'easeOutQuart' }
            },
            plugins: [{
                id: 'centreText',
                afterDraw(chart) {
                    const { ctx: c, chartArea: { top, right, bottom, left } } = chart;
                    const cx = (left + right) / 2;
                    const cy = (top + bottom) / 2;
                    c.save();
                    c.textAlign    = 'center';
                    c.textBaseline = 'middle';
                    c.fillStyle    = '#4A3728';
                    c.font         = 'bold 22px "Segoe UI", Calibri, Arial';
                    c.fillText(successRate + '%', cx, cy - 10);
                    c.font         = '12px "Segoe UI", Calibri, Arial';
                    c.fillStyle    = '#9C8B7A';
                    c.fillText('delivered', cx, cy + 12);
                    c.restore();
                }
            }]
        });
    }
    buildEmailDonut();

    /* ─────────────────────────────────────────────
       9. STAT CARD FADE-IN (Intersection Observer)
    ───────────────────────────────────────────── */
    if ('IntersectionObserver' in window) {
        const cards = document.querySelectorAll('.stat-card[data-animate]');
        const obs = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.style.opacity   = '1';
                    entry.target.style.transform = 'translateY(0)';
                    obs.unobserve(entry.target);
                }
            });
        }, { threshold: 0.1 });
        cards.forEach(function (card) {
            card.style.opacity    = '0';
            card.style.transform  = 'translateY(12px)';
            card.style.transition = 'opacity 0.45s ease, transform 0.45s ease';
            obs.observe(card);
        });
    }

    console.log('Docu-Weave · Admin Overview — Professional Charts Loaded');
});