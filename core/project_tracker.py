import re
from datetime import datetime
from database.db_manager import db

def extract_and_link_project(file_id: int, file_name: str, text: str, entities: dict, department: str):
    combined = f"{file_name}\n{text}"
    lower_text = combined.lower()

    proj_id_match = re.search(r'\b((?:PRJ|PROJ|NPD|RND)[-_]?\d{2,6}(?:[-_]\d{1,4})?)\b', combined, re.I)
    proj_name_match = re.search(r'(?:project\s*name|project\s*title)\s*[:|-]\s*([^\n]{3,70})', combined, re.I)

    if not proj_id_match and not proj_name_match and "project" not in lower_text:
        return

    project_code = proj_id_match.group(1).upper() if proj_id_match else f"PRJ-AUTO-{abs(hash(file_name)) % 10000}"
    project_name = proj_name_match.group(1).strip() if proj_name_match else entities.get("doc_title", file_name)[:60]

    pm_match = re.search(r'(?:project\s*manager|project\s*owner|lead\s*engineer)\s*[:|-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})', combined)
    pm_name = pm_match.group(1).strip() if pm_match else "Unknown"

    start_match = re.search(r'(?:start\s*date|commencement)\s*[:|-]\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})', combined, re.I)
    end_match = re.search(r'(?:expected\s*completion|target\s*date|deadline|end\s*date)\s*[:|-]\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})', combined, re.I)

    start_date = start_match.group(1) if start_match else None
    expected_end = end_match.group(1) if end_match else None

    status = "Needs Verification"
    progress = 0

    if "project completed" in lower_text or "status: completed" in lower_text or "signed off" in lower_text:
        status = "Completed"
        progress = 100
    elif "status: cancelled" in lower_text or "project cancelled" in lower_text:
        status = "Cancelled"
    elif "status: on hold" in lower_text or "on hold" in lower_text:
        status = "On Hold"
    elif "under review" in lower_text or "for approval" in lower_text:
        status = "Under Review"
        progress = 80
    elif "in progress" in lower_text or "ongoing" in lower_text or "execution" in lower_text:
        status = "In Progress"
        progress = 50
    elif "planning" in lower_text or "feasibility" in lower_text:
        status = "Planning"
        progress = 20
    elif "not started" in lower_text:
        status = "Not Started"
        progress = 0

    if expected_end and status not in {"Completed", "Cancelled"}:
        try:
            norm_date = expected_end.replace("/", "-")
            if len(norm_date.split("-")[0]) == 4:
                dt_end = datetime.strptime(norm_date, "%Y-%m-%d")
            else:
                dt_end = datetime.strptime(norm_date, "%d-%m-%Y")
            if dt_end.date() < datetime.now().date():
                status = "Delayed"
        except ValueError:
            pass

    prog_match = re.search(r'(?:progress|completion)\s*[:|-]?\s*(\d{1,3})\s*%', lower_text)
    if prog_match:
        val = int(prog_match.group(1))
        if 0 <= val <= 100:
            progress = val

    conn = db.get_conn()
    existing = conn.execute("SELECT id, status, customer_name, department FROM projects WHERE project_code = ?", (project_code,)).fetchone()

    if existing:
        project_id = existing["id"]
        if existing["customer_name"] == "Unknown" and entities.get("customer_name") != "Unknown":
            conn.execute("UPDATE projects SET customer_name = ? WHERE id = ?", (entities["customer_name"], project_id))
        if existing["department"] == "Needs Verification" and department != "Needs Verification":
            conn.execute("UPDATE projects SET department = ? WHERE id = ?", (department, project_id))
    else:
        cur = conn.execute("""
            INSERT INTO projects (
                project_code, project_name, customer_name, department, project_manager,
                start_date, expected_end_date, project_year, category, description,
                status, progress_pct, milestones
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project_code,
            project_name,
            entities.get("customer_name", "Unknown"),
            department,
            pm_name,
            start_date,
            expected_end,
            entities.get("effective_year", entities.get("doc_year", "Unknown")),
            entities.get("doc_category", "Engineering Project"),
            f"Auto-indexed from {file_name}",
            status,
            progress,
            "Initial Document Indexed"
        ))
        project_id = cur.lastrowid

    conn.execute("INSERT OR IGNORE INTO project_documents (project_id, file_id) VALUES (?, ?)", (project_id, file_id))
    conn.commit()
