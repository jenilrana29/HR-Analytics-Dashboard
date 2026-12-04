// ===================== Global state =====================
const state = { department: 'all', location: 'all', gender: 'all', empPage: 1 };
const charts = {}; // keyed by canvas id, so we can destroy/rebuild on filter change
const loadedSections = new Set();

Chart.defaults.color = '#64748B';
Chart.defaults.font.family = "'Inter', sans-serif";
Chart.defaults.borderColor = '#E2E8F0';
const PALETTE = ['#F59E0B', '#0D9488', '#6D5FD8', '#DB2777', '#059669', '#3B82F6', '#B45309', '#DC2626', '#8B5CF6', '#16A34A'];

function fmtMoney(n) {
  if (n >= 10000000) return '₹' + (n / 10000000).toFixed(2) + 'Cr';
  if (n >= 100000) return '₹' + (n / 100000).toFixed(2) + 'L';
  return '₹' + Number(n).toLocaleString('en-IN');
}
function qs(params) {
  const p = new URLSearchParams(params);
  return p.toString();
}
function filterParams(extra = {}) {
  return { department: state.department, location: state.location, gender: state.gender, ...extra };
}
async function getJSON(url) {
  const res = await fetch(url);
  return res.json();
}
function destroyChart(id) {
  if (charts[id]) { charts[id].destroy(); delete charts[id]; }
}
function baseOpts(extra = {}) {
  return Object.assign({
    responsive: true, maintainAspectRatio: false,
    plugins: { legend: { labels: { boxWidth: 10, font: { size: 11.5 } } } },
    scales: { x: { grid: { display: false } }, y: { grid: { color: '#EEF1F6' } } }
  }, extra);
}

// ===================== Navigation =====================
document.querySelectorAll('.nav-item').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
    btn.classList.add('active');
    const target = btn.dataset.section;
    document.getElementById('sec-' + target).classList.add('active');
    loadSection(target);
  });
});

function loadSection(name, force = false) {
  if (loadedSections.has(name) && !force) return;
  loadedSections.add(name);
  const map = {
    overview: loadOverview, attrition: loadAttrition, diversity: loadDiversity,
    performance: loadPerformance, compensation: loadCompensation, recruitment: loadRecruitment,
    employees: loadEmployees, livemonitor: () => {}, // live monitor driven by poller
  };
  (map[name] || (() => {}))();
}

// ===================== Filters =====================
['f-department', 'f-location', 'f-gender'].forEach(id => {
  document.getElementById(id).addEventListener('change', (e) => {
    const key = id.replace('f-', '');
    state[key] = e.target.value;
    loadedSections.clear();
    const active = document.querySelector('.nav-item.active').dataset.section;
    loadSection(active, true);
  });
});
document.getElementById('btnReset').addEventListener('click', () => {
  ['f-department', 'f-location', 'f-gender'].forEach(id => document.getElementById(id).value = 'all');
  state.department = state.location = state.gender = 'all';
  loadedSections.clear();
  const active = document.querySelector('.nav-item.active').dataset.section;
  loadSection(active, true);
});
function exportCSV() {
  window.location.href = '/api/employees/export.csv?' + qs(filterParams());
}

// ===================== KPI card helper =====================
function kpiCard(label, value, accent, delta) {
  return `<div class="kpi-card" style="--accent:${accent}">
    <div class="kpi-label">${label}</div>
    <div class="kpi-value">${value}</div>
    ${delta ? `<div class="kpi-delta">${delta}</div>` : ''}
  </div>`;
}

// ===================== OVERVIEW =====================
async function loadOverview() {
  const k = await getJSON('/api/kpis?' + qs(filterParams()));
  document.getElementById('kpiGrid').innerHTML =
    kpiCard('Active Headcount', k.total_headcount.toLocaleString('en-IN'), '#F59E0B') +
    kpiCard('Attrition Rate', k.attrition_rate + '%', '#DC2626') +
    kpiCard('Avg Salary', fmtMoney(k.avg_salary), '#0D9488') +
    kpiCard('Avg Tenure', k.avg_tenure + ' yrs', '#6D5FD8') +
    kpiCard('Avg Engagement', k.avg_engagement + '/10', '#059669') +
    kpiCard('High Attrition-Risk', k.high_risk_count, '#DC2626') +
    kpiCard('Open Positions', k.open_positions, '#B45309') +
    kpiCard('Overtime %', k.overtime_pct + '%', '#DB2777');

  const trends = await getJSON('/api/trends');
  destroyChart('chartTrendHeadcount');
  charts.chartTrendHeadcount = new Chart(document.getElementById('chartTrendHeadcount'), {
    type: 'line',
    data: {
      labels: trends.map(t => t.month),
      datasets: [
        { label: 'Headcount', data: trends.map(t => t.headcount), borderColor: '#F59E0B', backgroundColor: 'rgba(245,158,11,.10)', fill: true, tension: .35, yAxisID: 'y' },
        { label: 'Attrition %', data: trends.map(t => t.attrition_rate), borderColor: '#DC2626', tension: .35, yAxisID: 'y1' },
      ]
    },
    options: baseOpts({ scales: { x: { grid: { display: false } }, y: { grid: { color: '#EEF1F6' } }, y1: { position: 'right', grid: { display: false } } } })
  });

  destroyChart('chartTrendEngagement');
  charts.chartTrendEngagement = new Chart(document.getElementById('chartTrendEngagement'), {
    type: 'line',
    data: {
      labels: trends.map(t => t.month),
      datasets: [
        { label: 'Engagement', data: trends.map(t => t.avg_engagement), borderColor: '#0D9488', tension: .35 },
        { label: 'Satisfaction', data: trends.map(t => t.avg_satisfaction), borderColor: '#6D5FD8', tension: .35 },
      ]
    },
    options: baseOpts()
  });

  destroyChart('chartGenderDonut');
  const genderEntries = Object.entries(k.gender_ratio);
  charts.chartGenderDonut = new Chart(document.getElementById('chartGenderDonut'), {
    type: 'doughnut',
    data: { labels: genderEntries.map(e => e[0]), datasets: [{ data: genderEntries.map(e => e[1]), backgroundColor: PALETTE, borderWidth: 0 }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } } }
  });

  destroyChart('chartHiresExits');
  charts.chartHiresExits = new Chart(document.getElementById('chartHiresExits'), {
    type: 'bar',
    data: {
      labels: trends.map(t => t.month),
      datasets: [
        { label: 'Hires', data: trends.map(t => t.hires), backgroundColor: '#059669' },
        { label: 'Exits', data: trends.map(t => t.exits), backgroundColor: '#DC2626' },
      ]
    },
    options: baseOpts()
  });
}

// ===================== ATTRITION =====================
async function loadAttrition() {
  const d = await getJSON('/api/attrition?' + qs(filterParams()));

  destroyChart('chartAttrDept');
  charts.chartAttrDept = new Chart(document.getElementById('chartAttrDept'), {
    type: 'bar',
    data: { labels: d.by_department.map(r => r.department), datasets: [{ label: 'Attrition %', data: d.by_department.map(r => r.attrition_rate), backgroundColor: '#DC2626' }] },
    options: baseOpts({ indexAxis: 'y' })
  });

  destroyChart('chartAttrReason');
  charts.chartAttrReason = new Chart(document.getElementById('chartAttrReason'), {
    type: 'pie',
    data: { labels: d.by_reason.map(r => r.reason), datasets: [{ data: d.by_reason.map(r => r.count), backgroundColor: PALETTE }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { boxWidth: 9, font: { size: 10.5 } } } } }
  });

  destroyChart('chartAttrAge');
  charts.chartAttrAge = new Chart(document.getElementById('chartAttrAge'), {
    type: 'bar',
    data: { labels: d.by_age_group.map(r => r.age_group), datasets: [{ label: 'Attrition %', data: d.by_age_group.map(r => r.attrition_rate), backgroundColor: '#F59E0B' }] },
    options: baseOpts()
  });

  destroyChart('chartAttrTenure');
  charts.chartAttrTenure = new Chart(document.getElementById('chartAttrTenure'), {
    type: 'bar',
    data: { labels: d.by_tenure_group.map(r => r.tenure_group), datasets: [{ label: 'Attrition %', data: d.by_tenure_group.map(r => r.attrition_rate), backgroundColor: '#6D5FD8' }] },
    options: baseOpts()
  });

  const risk = await getJSON('/api/attrition-risk?' + qs(filterParams()));
  const thead = ['ID', 'Name', 'Dept', 'Role', 'Tenure', 'Engagement', 'Satisfaction', 'Risk'];
  document.querySelector('#tblRisk thead').innerHTML = '<tr>' + thead.map(h => `<th>${h}</th>`).join('') + '</tr>';
  document.querySelector('#tblRisk tbody').innerHTML = risk.map(r => {
    const cls = r.attrition_risk >= 0.45 ? 'risk-high' : (r.attrition_risk >= 0.25 ? 'risk-med' : 'risk-low');
    return `<tr><td>${r.employee_id}</td><td>${r.name}</td><td>${r.department}</td><td>${r.role}</td>
      <td>${r.tenure_years} yr</td><td>${r.engagement_score}</td><td>${r.satisfaction_score}</td>
      <td><span class="risk-badge ${cls}">${(r.attrition_risk * 100).toFixed(0)}%</span></td></tr>`;
  }).join('');
}

// ===================== DIVERSITY =====================
async function loadDiversity() {
  const d = await getJSON('/api/diversity?' + qs(filterParams()));

  const depts = [...new Set(d.gender_by_department.map(r => r.department))];
  const genders = [...new Set(d.gender_by_department.map(r => r.gender))];
  destroyChart('chartGenderDept');
  charts.chartGenderDept = new Chart(document.getElementById('chartGenderDept'), {
    type: 'bar',
    data: {
      labels: depts,
      datasets: genders.map((g, i) => ({
        label: g, backgroundColor: PALETTE[i],
        data: depts.map(dep => (d.gender_by_department.find(r => r.department === dep && r.gender === g) || {}).count || 0)
      }))
    },
    options: baseOpts({ scales: { x: { stacked: true, grid: { display: false } }, y: { stacked: true, grid: { color: '#EEF1F6' } } } })
  });

  destroyChart('chartAgeDist');
  charts.chartAgeDist = new Chart(document.getElementById('chartAgeDist'), {
    type: 'bar',
    data: { labels: d.age_distribution.map(r => r.age_group), datasets: [{ label: 'Employees', data: d.age_distribution.map(r => r.count), backgroundColor: '#0D9488' }] },
    options: baseOpts()
  });

  destroyChart('chartEducation');
  charts.chartEducation = new Chart(document.getElementById('chartEducation'), {
    type: 'polarArea',
    data: { labels: d.education_distribution.map(r => r.education), datasets: [{ data: d.education_distribution.map(r => r.count), backgroundColor: PALETTE.map(c => c + 'CC') }] },
    options: { responsive: true, maintainAspectRatio: false }
  });

  const payDepts = [...new Set(d.pay_by_gender_dept.map(r => r.department))];
  const payGenders = [...new Set(d.pay_by_gender_dept.map(r => r.gender))];
  destroyChart('chartPayGap');
  charts.chartPayGap = new Chart(document.getElementById('chartPayGap'), {
    type: 'bar',
    data: {
      labels: payDepts,
      datasets: payGenders.map((g, i) => ({
        label: g, backgroundColor: PALETTE[i],
        data: payDepts.map(dep => (d.pay_by_gender_dept.find(r => r.department === dep && r.gender === g) || {}).salary || 0)
      }))
    },
    options: baseOpts()
  });
}

// ===================== PERFORMANCE =====================
async function loadPerformance() {
  const d = await getJSON('/api/performance?' + qs(filterParams()));

  document.getElementById('perfKpiGrid').innerHTML =
    kpiCard('Promotion Rate', d.promotion_rate + '%', '#059669') +
    kpiCard('Avg Trainings / Employee', d.avg_trainings, '#0D9488');

  destroyChart('chartPerfDist');
  charts.chartPerfDist = new Chart(document.getElementById('chartPerfDist'), {
    type: 'bar',
    data: { labels: d.rating_distribution.map(r => 'Rating ' + r.rating), datasets: [{ label: 'Employees', data: d.rating_distribution.map(r => r.count), backgroundColor: PALETTE }] },
    options: baseOpts()
  });

  destroyChart('chartPerfDept');
  charts.chartPerfDept = new Chart(document.getElementById('chartPerfDept'), {
    type: 'radar',
    data: { labels: d.avg_rating_by_department.map(r => r.department), datasets: [{ label: 'Avg Rating', data: d.avg_rating_by_department.map(r => r.performance_rating), backgroundColor: 'rgba(245,158,11,.18)', borderColor: '#F59E0B' }] },
    options: { responsive: true, maintainAspectRatio: false, scales: { r: { grid: { color: '#E2E8F0' }, angleLines: { color: '#E2E8F0' }, pointLabels: { font: { size: 10.5 } } } } }
  });

  const thead = ['ID', 'Name', 'Dept', 'Role', 'Rating', 'Engagement', 'Tenure'];
  document.querySelector('#tblTopPerf thead').innerHTML = '<tr>' + thead.map(h => `<th>${h}</th>`).join('') + '</tr>';
  document.querySelector('#tblTopPerf tbody').innerHTML = d.top_performers.map(r =>
    `<tr><td>${r.employee_id}</td><td>${r.name}</td><td>${r.department}</td><td>${r.role}</td><td>${r.performance_rating}</td><td>${r.engagement_score}</td><td>${r.tenure_years} yr</td></tr>`
  ).join('');
}

// ===================== COMPENSATION =====================
async function loadCompensation() {
  const d = await getJSON('/api/compensation?' + qs(filterParams()));

  document.getElementById('compKpiGrid').innerHTML =
    kpiCard('Monthly Payroll', fmtMoney(d.total_payroll_monthly), '#F59E0B') +
    kpiCard('Male Avg Pay', fmtMoney((d.gender_pay.find(g => g.gender === 'Male') || {}).salary || 0), '#0D9488') +
    kpiCard('Female Avg Pay', fmtMoney((d.gender_pay.find(g => g.gender === 'Female') || {}).salary || 0), '#DB2777');

  destroyChart('chartSalaryDept');
  charts.chartSalaryDept = new Chart(document.getElementById('chartSalaryDept'), {
    type: 'bar',
    data: { labels: d.by_department.map(r => r.department), datasets: [{ label: 'Avg Salary', data: d.by_department.map(r => r.mean), backgroundColor: '#F59E0B' }] },
    options: baseOpts({ indexAxis: 'y' })
  });

  destroyChart('chartSalaryBands');
  charts.chartSalaryBands = new Chart(document.getElementById('chartSalaryBands'), {
    type: 'doughnut',
    data: { labels: d.salary_bands.map(r => r.band), datasets: [{ data: d.salary_bands.map(r => r.count), backgroundColor: PALETTE }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } } }
  });

  const thead = ['Department', 'Role', 'Avg Salary'];
  document.querySelector('#tblTopRoles thead').innerHTML = '<tr>' + thead.map(h => `<th>${h}</th>`).join('') + '</tr>';
  document.querySelector('#tblTopRoles tbody').innerHTML = d.top_paid_roles.map(r =>
    `<tr><td>${r.department}</td><td>${r.role}</td><td>${fmtMoney(r.salary)}</td></tr>`
  ).join('');
}

// ===================== RECRUITMENT =====================
async function loadRecruitment() {
  const d = await getJSON('/api/recruitment?' + qs(filterParams()));

  destroyChart('chartFunnel');
  charts.chartFunnel = new Chart(document.getElementById('chartFunnel'), {
    type: 'bar',
    data: { labels: d.funnel.map(r => r.stage), datasets: [{ label: 'Candidates', data: d.funnel.map(r => r.count), backgroundColor: PALETTE }] },
    options: baseOpts({ indexAxis: 'y' })
  });

  destroyChart('chartSource');
  charts.chartSource = new Chart(document.getElementById('chartSource'), {
    type: 'pie',
    data: { labels: d.by_source.map(r => r.source), datasets: [{ data: d.by_source.map(r => r.applications), backgroundColor: PALETTE }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { boxWidth: 9, font: { size: 10.5 } } } } }
  });

  const thead = ['Department', 'Open Reqs'];
  document.querySelector('#tblReqs thead').innerHTML = '<tr>' + thead.map(h => `<th>${h}</th>`).join('') + `<th>Avg Time to Fill</th>`;
  document.querySelector('#tblReqs tbody').innerHTML = d.by_department.map(r =>
    `<tr><td>${r.department}</td><td>${r.open_reqs}</td><td>${d.avg_time_to_fill} days</td></tr>`
  ).join('');
}

// ===================== EMPLOYEE DIRECTORY =====================
async function loadEmployees() {
  const search = document.getElementById('empSearch').value;
  const status = document.getElementById('empStatus').value;
  const sort_by = document.getElementById('empSort').value;
  const params = filterParams({ q: search, status, sort_by, page: state.empPage, page_size: 15 });
  const d = await getJSON('/api/employees?' + qs(params));

  const thead = ['ID', 'Name', 'Gender', 'Age', 'Dept', 'Role', 'Location', 'Tenure', 'Salary', 'Rating', 'Status', 'Risk'];
  document.querySelector('#tblEmployees thead').innerHTML = '<tr>' + thead.map(h => `<th>${h}</th>`).join('') + '</tr>';
  document.querySelector('#tblEmployees tbody').innerHTML = d.results.map(r => {
    const riskCls = r.attrition_risk >= 0.45 ? 'risk-high' : (r.attrition_risk >= 0.25 ? 'risk-med' : 'risk-low');
    return `<tr><td>${r.employee_id}</td><td>${r.name}</td><td>${r.gender}</td><td>${r.age}</td><td>${r.department}</td>
      <td>${r.role}</td><td>${r.location}</td><td>${r.tenure_years} yr</td><td>${fmtMoney(r.salary)}</td><td>${r.performance_rating}</td>
      <td><span class="pill ${r.is_active ? 'active' : 'exited'}">${r.is_active ? 'Active' : 'Exited'}</span></td>
      <td><span class="risk-badge ${riskCls}">${(r.attrition_risk * 100).toFixed(0)}%</span></td></tr>`;
  }).join('');

  const totalPages = Math.max(1, Math.ceil(d.total / d.page_size));
  document.getElementById('pagerInfo').textContent = `Page ${d.page} of ${totalPages} · ${d.total} employees`;
  document.getElementById('pagerPrev').disabled = d.page <= 1;
  document.getElementById('pagerNext').disabled = d.page >= totalPages;
}
document.getElementById('empSearch').addEventListener('input', debounce(() => { state.empPage = 1; loadEmployees(); }, 350));
document.getElementById('empStatus').addEventListener('change', () => { state.empPage = 1; loadEmployees(); });
document.getElementById('empSort').addEventListener('change', () => { state.empPage = 1; loadEmployees(); });
document.getElementById('pagerPrev').addEventListener('click', () => { if (state.empPage > 1) { state.empPage--; loadEmployees(); } });
document.getElementById('pagerNext').addEventListener('click', () => { state.empPage++; loadEmployees(); });
function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }

// ===================== LIVE MONITOR + TICKER =====================
async function pollLive() {
  const d = await getJSON('/api/live');

  // ticker
  const tickerItems = [
    `Clock-ins today: ${d.clock_ins_today}`,
    `Clock-outs today: ${d.clock_outs_today}`,
    `On leave: ${d.on_leave_today}`,
    `Open HR tickets: ${d.open_tickets}`,
    `New applications today: ${d.new_applications_today}`,
    `Pending approvals: ${d.pending_approvals}`,
  ];
  const track = tickerItems.map(t => `${t}<span>◆</span>`).join(' ');
  document.getElementById('tickerTrack').innerHTML = track + track; // duplicate for seamless loop

  document.getElementById('tickerClock').textContent = new Date().toLocaleTimeString('en-IN', { hour12: false });

  // live monitor section KPIs + feed (cheap enough to always update)
  document.getElementById('liveKpiGrid').innerHTML =
    kpiCard('Clock-ins Today', d.clock_ins_today, '#059669') +
    kpiCard('Clock-outs Today', d.clock_outs_today, '#F59E0B') +
    kpiCard('On Leave Today', d.on_leave_today, '#6D5FD8') +
    kpiCard('Open HR Tickets', d.open_tickets, '#DC2626') +
    kpiCard('New Applications', d.new_applications_today, '#0D9488') +
    kpiCard('Pending Approvals', d.pending_approvals, '#B45309');

  document.getElementById('liveFeed').innerHTML = d.events.map(e =>
    `<div class="feed-item"><span class="feed-time">${e.time}</span><span class="feed-text">${e.text}</span></div>`
  ).join('');
}
setInterval(pollLive, 3000);

// ===================== Init =====================
pollLive();
loadSection('overview');
