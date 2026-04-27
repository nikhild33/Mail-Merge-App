/* ===================================================
   OVERVIEW.JS — Admin Analytics  |  Docu-Weave
   Professional vertical bar charts, doughnut,
   smooth counters, show-more sections.
   =================================================== */

document.addEventListener('DOMContentLoaded', function () {

    /* ─────────────────────────────────────────────
       DESIGN TOKENS — Classic & Professional Palette
    ───────────────────────────────────────────── */
    const PALETTE = {
        navy:       '#1B3A5C',
        navyMid:    '#2C5282',
        steel:      '#2D6A9F',
        slate:      '#4A7FA5',
        slateLight: '#7FAEC8',
        gold:       '#B8860B',
        goldLight:  '#D4A82A',
        teal:       '#1A6B5A',
        tealLight:  '#2D9B80',
        crimson:    '#8B1A1A',
        ink:        '#1C2C3E',
        inkMid:     '#3D5068',
        inkLight:   '#6B82A0',
        gridLine:   'rgba(27,58,92,0.07)',
        text:       '#2C3E50',
        textMuted:  '#6B82A0',
    };

    /* Bar palette — 10 classic professional tones */
    const BAR_COLORS = [
        '#1B3A5C', '#2C5282', '#2D6A9F', '#4A7FA5',
        '#1A6B5A', '#2D9B80', '#5A7FA0', '#8B6914',
        '#6B3D3D', '#7FAEC8'
    ];

    /* ─────────────────────────────────────────────
       HELPERS
    ───────────────────────────────────────────── */
    function easeOut(t) { return 1 - Math.pow(1 - t, 3); }
    function parseLabels(str) {
        return (str || '').split('|').map(s => s.trim()).filter(Boolean);
    }
    function parseNums(str) {
        return (str || '').split(',').map(s => parseInt(s.trim(), 10)).filter(n => !isNaN(n));
    }
    /* Truncate long labels for chart axis */
    function truncLabel(s, max) {
        return s.length > max ? s.slice(0, max - 1) + '…' : s;
    }

    /* ─────────────────────────────────────────────
       GLOBAL CHART.JS DEFAULTS
    ───────────────────────────────────────────── */
    Chart.defaults.font.family = "'Inter', 'Segoe UI', Calibri, Arial, sans-serif";
    Chart.defaults.color       = PALETTE.textMuted;

    const TOOLTIP_STYLE = {
        backgroundColor:  '#1C2C3E',
        titleColor:       '#FFFFFF',
        bodyColor:        '#B0C4D8',
        borderColor:      'rgba(255,255,255,0.10)',
        borderWidth:      1,
        cornerRadius:     10,
        padding:          12,
        boxPadding:       4,
        titleFont:        { size: 12, weight: '700' },
        bodyFont:         { size: 12 },
        displayColors:    false,
    };

    /* Vertical bar options factory */
    function verticalBarOpts(labelMaxLen) {
        labelMaxLen = labelMaxLen || 14;
        return {
            indexAxis: 'x',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    ...TOOLTIP_STYLE,
                    callbacks: {
                        title: ctx => ctx[0].label,
                    }
                }
            },
            scales: {
                x: {
                    grid:  { display: false },
                    ticks: {
                        color: PALETTE.text,
                        font:  { size: 11, weight: '500' },
                        maxRotation: 35,
                        minRotation: 20,
                        callback: function(val, idx) {
                            const lbl = this.getLabelForValue(val);
                            return truncLabel(lbl, labelMaxLen);
                        }
                    },
                    border: { color: 'rgba(27,58,92,0.12)' }
                },
                y: {
                    grid:  { color: PALETTE.gridLine, drawBorder: false },
                    ticks: {
                        color: PALETTE.textMuted,
                        font:  { size: 11 },
                        precision: 0,
                        callback: v => Number.isInteger(v) ? v : null,
                    },
                    border: { color: 'transparent' },
                    beginAtZero: true,
                }
            },
            animation: { duration: 750, easing: 'easeOutQuart' },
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
       5. USER BREAKDOWN — show more / less
    ───────────────────────────────────────────── */
    const userToggleBtn   = document.getElementById('userToggleBtn');
    const userToggleLabel = document.getElementById('userToggleLabel');
    const userExtraRows   = document.querySelectorAll('.user-row.user-extra');
    if (userToggleBtn && userExtraRows.length) {
        let expanded = false;
        const hiddenCount = userExtraRows.length;
        userToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            userExtraRows.forEach(row => {
                row.classList.toggle('visible', expanded);
            });
            userToggleBtn.classList.toggle('expanded', expanded);
            if (userToggleLabel) {
                userToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more user' + (hiddenCount !== 1 ? 's' : '');
            }
            if (expanded) animateBars();
        });
    }

    /* ─────────────────────────────────────────────
       6. USER BREAKDOWN — view toggle + VERTICAL CHART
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
        const dataEl = document.getElementById('userChartData');
        if (!dataEl) return;
        const labels    = parseLabels(dataEl.getAttribute('data-labels'));
        const merges    = parseNums(dataEl.getAttribute('data-merges'));
        const templates = parseNums(dataEl.getAttribute('data-templates'));
        const data      = mode === 'merges' ? merges : templates;
        const labelStr  = mode === 'merges' ? 'Merges' : 'Templates';

        if (userChartInstance) { userChartInstance.destroy(); userChartInstance = null; }
        const canvas = document.getElementById('userChart');
        if (!canvas) return;

        /* Assign colors cycling through palette */
        const bgColors = data.map((_, i) => BAR_COLORS[i % BAR_COLORS.length]);
        const borderColors = bgColors.map(c => c);

        const opts = verticalBarOpts(12);
        opts.plugins.tooltip.callbacks = {
            title: ctx => labels[ctx[0].dataIndex] || '',
            label: ctx => '  ' + labelStr + ': ' + ctx.parsed.y,
        };

        userChartInstance = new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: labelStr,
                    data,
                    backgroundColor: bgColors.map(c => c + 'CC'),
                    borderColor: borderColors,
                    borderWidth: 1.5,
                    borderRadius: { topLeft: 5, topRight: 5 },
                    borderSkipped: 'bottom',
                    barPercentage: 0.62,
                    categoryPercentage: 0.75,
                }]
            },
            options: opts,
            plugins: [{
                id: 'topLabels',
                afterDatasetDraw(chart) {
                    const { ctx: c } = chart;
                    chart.getDatasetMeta(0).data.forEach((bar, i) => {
                        const val = data[i];
                        if (!val) return;
                        c.save();
                        c.fillStyle    = PALETTE.ink;
                        c.font         = 'bold 11px "Inter","Segoe UI",Arial';
                        c.textAlign    = 'center';
                        c.textBaseline = 'bottom';
                        c.fillText(val, bar.x, bar.y - 4);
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
       7. CATEGORY — show more / less
    ───────────────────────────────────────────── */
    const catToggleBtn   = document.getElementById('catToggleBtn');
    const catToggleLabel = document.getElementById('catToggleLabel');
    const catExtraRows   = document.querySelectorAll('.cat-row.cat-extra');
    if (catToggleBtn && catExtraRows.length) {
        let expanded = false;
        const hiddenCount = catExtraRows.length;
        catToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            catExtraRows.forEach(row => row.classList.toggle('visible', expanded));
            catToggleBtn.classList.toggle('expanded', expanded);
            if (catToggleLabel) {
                catToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more categor' + (hiddenCount !== 1 ? 'ies' : 'y');
            }
        });
    }

    /* ─────────────────────────────────────────────
       8. TEMPLATE USAGE — view toggle + VERTICAL CHART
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

        /* Top 3 get gold/silver/bronze-ish shades, rest cycle */
        const bgColors = merges.map((_, i) => {
            if (i === 0) return '#1B3A5C';
            if (i === 1) return '#2C5282';
            if (i === 2) return '#B8860B';
            return BAR_COLORS[i % BAR_COLORS.length];
        });

        const opts = verticalBarOpts(13);
        opts.plugins.tooltip.callbacks = {
            title: ctx => labels[ctx[0].dataIndex] || '',
            label: ctx => '  Merges: ' + ctx.parsed.y,
        };

        tmplChartInstance = new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Merges',
                    data: merges,
                    backgroundColor: bgColors.map(c => c + 'CC'),
                    borderColor: bgColors,
                    borderWidth: 1.5,
                    borderRadius: { topLeft: 5, topRight: 5 },
                    borderSkipped: 'bottom',
                    barPercentage: 0.62,
                    categoryPercentage: 0.75,
                }]
            },
            options: opts,
            plugins: [{
                id: 'tmplTopLabels',
                afterDatasetDraw(chart) {
                    const { ctx: c } = chart;
                    chart.getDatasetMeta(0).data.forEach((bar, i) => {
                        const val = merges[i];
                        if (!val) return;
                        c.save();
                        c.fillStyle    = PALETTE.ink;
                        c.font         = 'bold 11px "Inter","Segoe UI",Arial';
                        c.textAlign    = 'center';
                        c.textBaseline = 'bottom';
                        c.fillText(val, bar.x, bar.y - 4);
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
       9. TEMPLATE TABLE — show more / less
    ───────────────────────────────────────────── */
    const tmplToggleBtn   = document.getElementById('tmplToggleBtn');
    const tmplToggleLabel = document.getElementById('tmplToggleLabel');
    const tmplExtraRows   = document.querySelectorAll('.tmpl-row.tmpl-extra');
    if (tmplToggleBtn && tmplExtraRows.length) {
        let expanded = false;
        const hiddenCount = tmplExtraRows.length;
        tmplToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            tmplExtraRows.forEach(row => row.classList.toggle('visible', expanded));
            tmplToggleBtn.classList.toggle('expanded', expanded);
            if (tmplToggleLabel) {
                tmplToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more template' + (hiddenCount !== 1 ? 's' : '');
            }
        });
    }

    /* ─────────────────────────────────────────────
       10. FIELD ANALYTICS — show more / less
    ───────────────────────────────────────────── */
    const fieldToggleBtn   = document.getElementById('fieldToggleBtn');
    const fieldToggleLabel = document.getElementById('fieldToggleLabel');
    const fieldExtraItems  = document.querySelectorAll('.template-item.field-extra');
    if (fieldToggleBtn && fieldExtraItems.length) {
        let expanded = false;
        const hiddenCount = fieldExtraItems.length;
        fieldToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            fieldExtraItems.forEach(item => item.classList.toggle('visible', expanded));
            fieldToggleBtn.classList.toggle('expanded', expanded);
            if (fieldToggleLabel) {
                fieldToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more';
            }
        });
    }

    /* ─────────────────────────────────────────────
       11. EMAIL HISTORY — show more / less
    ───────────────────────────────────────────── */
    const emailToggleBtn   = document.getElementById('emailToggleBtn');
    const emailToggleLabel = document.getElementById('emailToggleLabel');
    const emailExtraRows   = document.querySelectorAll('.email-hist-row.email-extra');
    if (emailToggleBtn && emailExtraRows.length) {
        let expanded = false;
        const hiddenCount = emailExtraRows.length;
        emailToggleBtn.addEventListener('click', function () {
            expanded = !expanded;
            emailExtraRows.forEach(row => row.classList.toggle('visible', expanded));
            emailToggleBtn.classList.toggle('expanded', expanded);
            if (emailToggleLabel) {
                emailToggleLabel.textContent = expanded
                    ? 'Show less'
                    : 'Show ' + hiddenCount + ' more email' + (hiddenCount !== 1 ? 's' : '');
            }
        });
    }

    /* ─────────────────────────────────────────────
       12. EMAIL DELIVERY — PROFESSIONAL DOUGHNUT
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
                    backgroundColor: ['rgba(27,107,90,0.88)', 'rgba(139,26,26,0.82)'],
                    borderColor:     ['#1A6B5A', '#8B1A1A'],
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
                        ...TOOLTIP_STYLE,
                        displayColors: true,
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
                    c.fillStyle    = PALETTE.navy;
                    c.font         = 'bold 22px "Inter","Segoe UI",Arial';
                    c.fillText(successRate + '%', cx, cy - 10);
                    c.font         = '12px "Inter","Segoe UI",Arial';
                    c.fillStyle    = PALETTE.textMuted;
                    c.fillText('delivered', cx, cy + 12);
                    c.restore();
                }
            }]
        });
    }
    buildEmailDonut();

    /* ─────────────────────────────────────────────
       13. STAT CARD FADE-IN (Intersection Observer)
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

    console.log('Docu-Weave · Admin Overview — Professional Vertical Charts Loaded');
});