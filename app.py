import os
import csv
import io
import threading
import subprocess
from datetime import datetime
from flask import Flask, render_template, request, jsonify, Response
from config import DEFAULT_SCAN_PATHS
from database.db_manager import db
from core.scanner import scanner
from core.nl_search import parse_and_search

app = Flask(__name__)

@app.route("/")
def index():
    return render_template("index.html", default_paths=DEFAULT_SCAN_PATHS)

@app.route("/api/scan/start", methods=["POST"])
def start_scan():
    data = request.get_json() or {}
    paths = data.get("paths", DEFAULT_SCAN_PATHS)
    valid_paths = [p.strip() for p in paths if p.strip()]
    if scanner.is_scanning:
        return jsonify({"status": "running", "stats": scanner.stats})

    t = threading.Thread(target=scanner.scan_directories, args=(valid_paths,), daemon=True)
    t.start()
    return jsonify({"status": "started", "paths": valid_paths})

@app.route("/api/scan/status", methods=["GET"])
def scan_status():
    return jsonify({"is_scanning": scanner.is_scanning, "stats": scanner.stats})

@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    conn = db.get_conn()
    total_files = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    classified_docs = conn.execute("SELECT COUNT(*) FROM files WHERE status='Processed'").fetchone()[0]
    personal_count = conn.execute("SELECT COUNT(*) FROM files WHERE classification='Personal'").fetchone()[0]
    company_count = conn.execute("SELECT COUNT(*) FROM files WHERE classification='Company'").fetchone()[0]
    unrecognized_count = conn.execute("SELECT COUNT(*) FROM files WHERE status='Unrecognized'").fetchone()[0]
    backup_count = conn.execute("SELECT COUNT(*) FROM files WHERE is_backup_file=1").fetchone()[0]
    media_count = conn.execute("SELECT COUNT(*) FROM files WHERE file_format IN ('Image', 'Audio/Video')").fetchone()[0]
    exact_dups = conn.execute("SELECT COUNT(*) FROM similarity_pairs WHERE match_type LIKE 'Exact%'").fetchone()[0]
    similar_docs = conn.execute("SELECT COUNT(*) FROM similarity_pairs WHERE match_type LIKE 'Content%'").fetchone()[0]

    by_year = [dict(r) for r in conn.execute("SELECT COALESCE(NULLIF(effective_year, 'Unknown'), doc_year) as label, COUNT(*) as count FROM files GROUP BY label ORDER BY label").fetchall()]
    by_dept = [dict(r) for r in conn.execute("SELECT department as label, COUNT(*) as count FROM files GROUP BY department ORDER BY count DESC").fetchall()]
    by_cust = [dict(r) for r in conn.execute("SELECT customer_name as label, COUNT(*) as count FROM files WHERE customer_name != 'Unknown' GROUP BY customer_name ORDER BY count DESC LIMIT 10").fetchall()]
    by_type = [dict(r) for r in conn.execute("SELECT doc_category as label, COUNT(*) as count FROM files GROUP BY doc_category ORDER BY count DESC").fetchall()]
    by_format = [dict(r) for r in conn.execute("SELECT file_format as label, COUNT(*) as count FROM files GROUP BY file_format").fetchall()]
    by_pc = [dict(r) for r in conn.execute("SELECT pc_name as label, COUNT(*) as count FROM files GROUP BY pc_name").fetchall()]

    total_projects = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    proj_by_status = [dict(r) for r in conn.execute("SELECT status as label, COUNT(*) as count FROM projects GROUP BY status").fetchall()]
    proj_by_dept = [dict(r) for r in conn.execute("SELECT department as label, COUNT(*) as count FROM projects GROUP BY department").fetchall()]
    hr_summary = [dict(r) for r in conn.execute("SELECT record_type as label, COUNT(*) as count FROM employee_records GROUP BY record_type").fetchall()]

    return jsonify({
        "kpis": {
            "total_files": total_files,
            "classified_docs": classified_docs,
            "personal_count": personal_count,
            "company_count": company_count,
            "unrecognized_count": unrecognized_count,
            "backup_count": backup_count,
            "media_count": media_count,
            "exact_dups": exact_dups,
            "similar_docs": similar_docs,
            "total_projects": total_projects
        },
        "charts": {
            "by_year": by_year,
            "by_dept": by_dept,
            "by_cust": by_cust,
            "by_type": by_type,
            "by_format": by_format,
            "by_pc": by_pc,
            "proj_by_status": proj_by_status,
            "proj_by_dept": proj_by_dept,
            "hr_summary": hr_summary
        }
    })

@app.route("/api/search", methods=["POST"])
def search():
    data = request.get_json() or {}
    res = parse_and_search(data.get("query", ""), data.get("filters", {}))
    for f in res["files"]:
        f.pop("extracted_text", None)
    return jsonify(res)

@app.route("/api/files/<int:file_id>/verify", methods=["POST"])
def verify_file(file_id):
    data = request.get_json() or {}
    conn = db.get_conn()
    conn.execute("""
        UPDATE files SET
            classification = COALESCE(?, classification),
            department = COALESCE(?, department),
            customer_name = COALESCE(?, customer_name),
            doc_category = COALESCE(?, doc_category),
            status = 'Processed',
            manual_verified = 1
        WHERE id = ?
    """, (
        data.get("classification"),
        data.get("department"),
        data.get("customer_name"),
        data.get("doc_category"),
        file_id
    ))
    conn.commit()
    return jsonify({"status": "updated"})

@app.route("/api/files/open", methods=["POST"])
def open_local_file():
    data = request.get_json() or {}
    file_path = data.get("file_path", "")
    if not file_path or not os.path.exists(file_path):
        return jsonify({"error": "File not found on disk"}), 404
    if os.name == "nt":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(file_path)])
    return jsonify({"status": "opened"})

@app.route("/api/unrecognized", methods=["GET"])
def get_unrecognized():
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT id, file_name, file_extension, file_format, file_path, pc_name,
               modified_date, is_backup_file, backup_source_label, creation_software_version,
               failure_reason, unrecognized_type, department, doc_category
        FROM files WHERE status = 'Unrecognized' ORDER BY id DESC
    """).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/similarity", methods=["GET"])
def get_similarity():
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT sp.id, sp.similarity_score, sp.match_type,
               f1.file_name as file1_name, f1.file_path as file1_path, f1.department as dept1, f1.modified_date as mod1, f1.customer_name as cust1,
               f2.file_name as file2_name, f2.file_path as file2_path, f2.department as dept2, f2.modified_date as mod2, f2.customer_name as cust2
        FROM similarity_pairs sp
        JOIN files f1 ON sp.file_id_1 = f1.id
        JOIN files f2 ON sp.file_id_2 = f2.id
        ORDER BY sp.similarity_score DESC LIMIT 200
    """).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/hr", methods=["GET"])
def get_hr_records():
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT er.*, f.file_name, f.file_path, f.modified_date
        FROM employee_records er
        LEFT JOIN files f ON er.file_id = f.id
        ORDER BY er.record_year DESC, er.employee_name ASC
    """).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/projects", methods=["GET"])
def get_projects():
    conn = db.get_conn()
    projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()]
    for p in projects:
        docs = conn.execute("""
            SELECT f.id, f.file_name, f.file_path, f.doc_category, f.doc_year, f.modified_date
            FROM files f
            JOIN project_documents pd ON f.id = pd.file_id
            WHERE pd.project_id = ?
        """, (p["id"],)).fetchall()
        p["documents"] = [dict(d) for d in docs]
        history = conn.execute("SELECT * FROM project_audit_log WHERE project_id = ? ORDER BY id DESC", (p["id"],)).fetchall()
        p["history"] = [dict(h) for h in history]
    return jsonify(projects)

@app.route("/api/projects/<int:project_id>/status", methods=["POST"])
def update_project_status(project_id):
    data = request.get_json() or {}
    new_status = data.get("status")
    progress_pct = data.get("progress_pct")
    updated_by = data.get("updated_by", "Authorized Admin")
    notes = data.get("notes", "")

    conn = db.get_conn()
    curr = conn.execute("SELECT status FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not curr:
        return jsonify({"error": "Project not found"}), 404

    old_status = curr["status"]
    actual_end = datetime.now().strftime("%Y-%m-%d") if new_status == "Completed" else None

    conn.execute("""
        UPDATE projects SET
            status = COALESCE(?, status),
            progress_pct = COALESCE(?, progress_pct),
            actual_end_date = COALESCE(?, actual_end_date)
        WHERE id = ?
    """, (new_status, progress_pct, actual_end, project_id))

    conn.execute("""
        INSERT INTO project_audit_log (project_id, old_status, new_status, updated_by, updated_at, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (project_id, old_status, new_status, updated_by, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), notes))
    conn.commit()
    return jsonify({"status": "updated"})

@app.route("/api/departments", methods=["GET", "POST"])
def manage_departments():
    conn = db.get_conn()
    if request.method == "POST":
        data = request.get_json() or {}
        name = data.get("name", "").strip()
        keywords = data.get("keywords", "").strip()
        if name and keywords:
            conn.execute("""
                INSERT INTO departments (name, keywords) VALUES (?, ?)
                ON CONFLICT(name) DO UPDATE SET keywords = excluded.keywords
            """, (name, keywords))
            conn.commit()
        return jsonify({"status": "saved"})
    rows = [dict(r) for r in conn.execute("SELECT * FROM departments ORDER BY name").fetchall()]
    return jsonify(rows)

@app.route("/api/hierarchy", methods=["GET"])
def get_hierarchy():
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT COALESCE(NULLIF(effective_year, 'Unknown'), doc_year) as doc_year,
               department, customer_name, doc_category, doc_type, COUNT(*) as count
        FROM files WHERE classification != 'Personal'
        GROUP BY doc_year, department, customer_name, doc_category, doc_type
        ORDER BY doc_year DESC, department, customer_name
    """).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/export/report", methods=["GET"])
def export_report():
    conn = db.get_conn()
    rows = conn.execute("""
        SELECT id, file_name, file_extension, file_format, created_date, modified_date,
               is_backup_file, backup_source_label, creation_software_version,
               classification, department, customer_name, employee_name, doc_category,
               COALESCE(NULLIF(effective_year, 'Unknown'), doc_year) as year_val, pc_name, file_path
        FROM files
    """).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "File Name", "Ext", "Format", "Created Date", "Modified Date",
        "Is Backup", "Backup Info", "Software Version", "Classification",
        "Department", "Customer", "Employee", "Category", "Year", "PC Name", "Path"
    ])
    for r in rows:
        writer.writerow(list(r))
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=SEI_Enterprise_Document_Report.csv"}
    )

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
