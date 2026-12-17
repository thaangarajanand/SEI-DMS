let charts = {};
let pollInterval = null;

document.querySelectorAll('.nav-item').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        const tab = btn.dataset.tab;
        document.getElementById(`tab-${tab}`).classList.add('active');

        if (tab === 'dashboard') loadAnalytics();
        if (tab === 'search') executeFilteredSearch();
        if (tab === 'projects') loadProjects();
        if (tab === 'hr') loadHR();
        if (tab === 'hierarchy') loadHierarchy();
        if (tab === 'similarity') loadSimilarity();
        if (tab === 'unrecognized') loadUnrecognized();
        if (tab === 'admin') loadDepartments();
    });
});

async function loadAnalytics() {
    const res = await fetch('/api/analytics');
    const data = await res.json();
    const k = data.kpis;

    document.getElementById('kpi-container').innerHTML = `
        <div class="kpi-card"><div class="label">Total Files Scanned</div><div class="value">${k.total_files}</div></div>
        <div class="kpi-card"><div class="label">Classified Documents</div><div class="value">${k.classified_docs}</div></div>
        <div class="kpi-card"><div class="label">Company Files</div><div class="value">${k.company_count}</div></div>
        <div class="kpi-card"><div class="label">Personal Files</div><div class="value">${k.personal_count}</div></div>
        <div class="kpi-card"><div class="label">Backup / Recovery Files</div><div class="value">${k.backup_count}</div></div>
        <div class="kpi-card"><div class="label">Image & Video Files</div><div class="value">${k.media_count}</div></div>
        <div class="kpi-card"><div class="label">Tracked Projects</div><div class="value">${k.total_projects}</div></div>
        <div class="kpi-card"><div class="label">Exact Duplicates (SHA-256)</div><div class="value">${k.exact_dups}</div></div>
        <div class="kpi-card"><div class="label">Similar Docs (TF-IDF)</div><div class="value">${k.similar_docs}</div></div>
        <div class="kpi-card"><div class="label">Unrecognized Files</div><div class="value">${k.unrecognized_count}</div></div>
    `;

    renderChart('chart-dept', 'bar', data.charts.by_dept, 'Files by Department (Date Starting)');
    renderChart('chart-year', 'line', data.charts.by_year, 'Documents by Year (Modified Date)');
    renderChart('chart-proj-status', 'doughnut', data.charts.proj_by_status, 'Project Status');
    renderChart('chart-format', 'pie', data.charts.by_format, 'File Formats');
    renderChart('chart-cust', 'bar', data.charts.by_cust, 'Customer Documents');
    renderChart('chart-hr', 'bar', data.charts.hr_summary, 'HR Records');
}

function renderChart(canvasId, type, items, label) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    if (charts[canvasId]) charts[canvasId].destroy();

    charts[canvasId] = new Chart(ctx, {
        type: type,
        data: {
            labels: items.map(i => i.label || 'Unknown'),
            datasets: [{
                label: label,
                data: items.map(i => i.count),
                backgroundColor: ['#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4', '#f97316', '#64748b', '#14b8a6'],
                borderColor: '#1e293b',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            plugins: { legend: { labels: { color: '#cbd5e1' } } },
            scales: (type === 'bar' || type === 'line') ? {
                x: { ticks: { color: '#94a3b8' } },
                y: { ticks: { color: '#94a3b8' }, beginAtZero: true }
            } : {}
        }
    });
}

async function triggerQuickScan() {
    await fetch('/api/scan/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}) });
    monitorScanStatus();
}

async function startCustomScan() {
    const raw = document.getElementById('scan-paths-input').value;
    const paths = raw.split('\n').map(s => s.trim()).filter(Boolean);
    await fetch('/api/scan/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ paths }) });
    monitorScanStatus();
}

function monitorScanStatus() {
    const pill = document.getElementById('scan-indicator');
    pill.className = 'status-pill scanning';
    if (pollInterval) clearInterval(pollInterval);

    pollInterval = setInterval(async () => {
        const res = await fetch('/api/scan/status');
        const data = await res.json();
        pill.textContent = `Scanning: ${data.stats.scanned} files...`;
        if (!data.is_scanning) {
            clearInterval(pollInterval);
            pill.className = 'status-pill idle';
            pill.textContent = `Last Scan: ${data.stats.scanned} files`;
            loadAnalytics();
        }
    }, 1500);
}

async function runGlobalNLSearch() {
    const q = document.getElementById('global-nl-input').value;
    document.querySelector('[data-tab="search"]').click();
    const res = await fetch('/api/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: q })
    });
    const data = await res.json();
    renderSearchResults(data.files);
}

async function executeFilteredSearch() {
    const backupVal = document.getElementById('f-backup').value;
    const filters = {
        keyword: document.getElementById('f-keyword').value,
        year: document.getElementById('f-year').value,
        department: document.getElementById('f-dept').value,
        format_category: document.getElementById('f-format').value,
        backup_only: backupVal === 'true',
        customer: document.getElementById('f-customer').value,
        employee: document.getElementById('f-employee').value,
        classification: document.getElementById('f-class').value,
        extension: document.getElementById('f-ext').value,
        pc_name: document.getElementById('f-pc').value
    };
    const res = await fetch('/api/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: document.getElementById('global-nl-input').value, filters })
    });
    const data = await res.json();
    renderSearchResults(data.files);
}

function resetSearchFilters() {
    ['f-keyword', 'f-year', 'f-dept', 'f-format', 'f-backup', 'f-customer', 'f-employee', 'f-class', 'f-ext', 'f-pc', 'global-nl-input'].forEach(id => {
        document.getElementById(id).value = '';
    });
    executeFilteredSearch();
}

function renderSearchResults(files) {
    document.getElementById('search-count').textContent = files.length;
    const tbody = document.getElementById('search-results-body');
    tbody.innerHTML = files.map(f => {
        const badgeCls = f.classification === 'Company' ? 'badge-company' : (f.classification === 'Personal' ? 'badge-personal' : 'badge-warn');
        const backupBadge = f.is_backup_file ? `<br><span class="badge badge-warn">${f.backup_source_label || 'Backup File'}</span>` : '';
        return `
        <tr>
            <td><strong>${f.file_name}</strong><br><small style="color:#94a3b8">${f.file_path}</small></td>
            <td>${f.file_format} (${f.file_extension || ''})${backupBadge}</td>
            <td><strong>Modified:</strong> ${f.modified_date || 'Unknown'}<br><small style="color:#94a3b8">Created: ${f.created_date || 'Unknown'}</small></td>
            <td><small>${f.creation_software_version || 'Unknown'}</small></td>
            <td><span class="badge ${badgeCls}">${f.classification}</span><br><small>${f.department}</small></td>
            <td>${f.customer_name}</td>
            <td>${f.pc_name}</td>
            <td>
                <button class="btn-outline btn-sm" onclick="openFileLocation('${f.file_path.replace(/\\/g, '\\\\')}')">Locate</button>
            </td>
        </tr>`;
    }).join('');
}

async function openFileLocation(filePath) {
    await fetch('/api/files/open', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: filePath })
    });
}

async function loadProjects() {
    const res = await fetch('/api/projects');
    const projects = await res.json();
    const container = document.getElementById('projects-container');
    if (!projects.length) {
        container.innerHTML = '<p style="color:#94a3b8">No projects indexed yet. Run a directory scan to detect project records.</p>';
        return;
    }
    container.innerHTML = projects.map(p => `
        <div class="proj-card">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <strong>${p.project_code}: ${p.project_name}</strong>
                <span class="badge badge-warn">${p.status}</span>
            </div>
            <p style="font-size:0.84rem; color:#94a3b8; margin-top:6px;">
                Dept: ${p.department} | Customer: ${p.customer_name} | PM: ${p.project_manager}
            </p>
            <div class="progress-bar"><div class="progress-fill" style="width:${p.progress_pct}%"></div></div>
            <div style="display:flex; justify-content:space-between; font-size:0.8rem; color:#cbd5e1;">
                <span>Progress: ${p.progress_pct}%</span>
                <span>Deadline: ${p.expected_end_date || 'Not Set'}</span>
            </div>
            <div style="margin-top:12px; display:flex; gap:6px;">
                <select id="status-sel-${p.id}" style="padding:6px; font-size:0.8rem;">
                    <option value="Not Started">Not Started</option>
                    <option value="Planning">Planning</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Under Review">Under Review</option>
                    <option value="On Hold">On Hold</option>
                    <option value="Delayed">Delayed</option>
                    <option value="Completed">Completed</option>
                    <option value="Cancelled">Cancelled</option>
                </select>
                <button class="btn-primary btn-sm" onclick="updateProjectStatus(${p.id})">Update</button>
            </div>
            <div style="margin-top:10px; font-size:0.8rem; color:#94a3b8;">
                Linked Docs (${p.documents.length}): ${p.documents.map(d => d.file_name).join(', ') || 'None'}
            </div>
        </div>
    `).join('');
}

async function updateProjectStatus(id) {
    const status = document.getElementById(`status-sel-${id}`).value;
    await fetch(`/api/projects/${id}/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, updated_by: 'Enterprise Admin', notes: 'Manual status verification' })
    });
    loadProjects();
}

async function loadHR() {
    const res = await fetch('/api/hr');
    const rows = await res.json();
    document.getElementById('hr-body').innerHTML = rows.map(r => `
        <tr>
            <td><strong>${r.employee_name}</strong></td>
            <td>${r.department}</td>
            <td><span class="badge badge-company">${r.record_type}</span></td>
            <td>${r.record_year}<br><small style="color:#94a3b8">Mod: ${r.modified_date || '-'}</small></td>
            <td>${r.technical_skills || '-'}</td>
            <td>${r.non_technical_skills || r.training_topic || r.appraisal_notes || '-'}</td>
            <td><span class="badge ${r.completeness_status === 'Complete' ? 'badge-success' : 'badge-warn'}">${r.completeness_status}</span></td>
        </tr>
    `).join('');
}

async function loadHierarchy() {
    const res = await fetch('/api/hierarchy');
    const rows = await res.json();
    document.getElementById('hierarchy-body').innerHTML = rows.map(r => `
        <tr>
            <td>${r.doc_year}</td>
            <td>${r.department}</td>
            <td>${r.customer_name}</td>
            <td>${r.doc_category}</td>
            <td>${r.doc_type}</td>
            <td><strong>${r.count}</strong></td>
        </tr>
    `).join('');
}

async function loadSimilarity() {
    const res = await fetch('/api/similarity');
    const rows = await res.json();
    document.getElementById('similarity-body').innerHTML = rows.map(r => `
        <tr>
            <td><span class="badge ${r.similarity_score === 100 ? 'badge-danger' : 'badge-warn'}">${r.match_type}</span></td>
            <td><strong>${r.similarity_score}%</strong></td>
            <td>${r.file1_name}<br><small style="color:#94a3b8">${r.file1_path} (Mod: ${r.mod1 || '-'})</small></td>
            <td>${r.file2_name}<br><small style="color:#94a3b8">${r.file2_path} (Mod: ${r.mod2 || '-'})</small></td>
            <td>${r.dept1} (${r.mod1 || '-'})</td>
        </tr>
    `).join('');
}

async function loadUnrecognized() {
    const res = await fetch('/api/unrecognized');
    const rows = await res.json();
    document.getElementById('unrecognized-body').innerHTML = rows.map(r => `
        <tr>
            <td><strong>${r.file_name}</strong><br><small style="color:#94a3b8">${r.file_path}</small></td>
            <td>${r.file_extension}</td>
            <td>${r.modified_date || 'Unknown'}</td>
            <td><span class="badge badge-danger">${r.unrecognized_type || 'Unsupported'}</span></td>
            <td>${r.failure_reason}</td>
            <td>${r.pc_name}</td>
            <td>
                <button class="btn-primary btn-sm" onclick="verifyUnrecognized(${r.id})">Mark Company</button>
            </td>
        </tr>
    `).join('');
}

async function verifyUnrecognized(id) {
    await fetch(`/api/files/${id}/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ classification: 'Company' })
    });
    loadUnrecognized();
}

async function loadDepartments() {
    const res = await fetch('/api/departments');
    const depts = await res.json();
    const sel = document.getElementById('f-dept');
    sel.innerHTML = '<option value="">All Departments</option>' + depts.map(d => `<option value="${d.name}">${d.name}</option>`).join('');

    document.getElementById('dept-list').innerHTML = depts.map(d => `
        <div class="dept-item"><strong>${d.name}:</strong> <span style="color:#94a3b8">${d.keywords}</span></div>
    `).join('');
}

async function saveDepartment() {
    const name = document.getElementById('new-dept-name').value;
    const keywords = document.getElementById('new-dept-kw').value;
    if (!name || !keywords) return;
    await fetch('/api/departments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, keywords })
    });
    document.getElementById('new-dept-name').value = '';
    document.getElementById('new-dept-kw').value = '';
    loadDepartments();
}

loadAnalytics();
loadDepartments();
