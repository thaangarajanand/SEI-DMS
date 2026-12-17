import re
from database.db_manager import db

def parse_and_search(nl_query: str = "", filters: dict = None) -> dict:
    filters = filters or {}
    q = nl_query.strip()
    q_lower = q.lower()

    extracted_filters = dict(filters)

    if not extracted_filters.get("year"):
        y_match = re.search(r'\b(20[0-3]\d)\b', q)
        if y_match:
            extracted_filters["year"] = y_match.group(1)

    if not extracted_filters.get("department"):
        depts = db.get_departments_dict().keys()
        for d in depts:
            if d.lower() in q_lower:
                extracted_filters["department"] = d
                break
        if "testing" in q_lower or "quality" in q_lower:
            extracted_filters["department"] = "Testing & Quality"

    if not extracted_filters.get("classification"):
        if "personal" in q_lower:
            extracted_filters["classification"] = "Personal"
        elif "company" in q_lower:
            extracted_filters["classification"] = "Company"

    if not extracted_filters.get("extension"):
        exts = re.findall(r'\b(prt|step|stp|pdf|docx|xlsx|csv|mp4|mp3|wav|jpg|jpeg|png|heic|urdf)\b', q_lower)
        if exts:
            extracted_filters["extensions"] = [f".{e}" for e in set(exts)]

    if not extracted_filters.get("format_category"):
        if "video" in q_lower or "audio" in q_lower:
            extracted_filters["format_category"] = "Audio/Video"
        elif "image" in q_lower or "photo" in q_lower:
            extracted_filters["format_category"] = "Image"

    if not extracted_filters.get("backup_only") and ("backup" in q_lower or "recovery" in q_lower):
        extracted_filters["backup_only"] = True

    if not extracted_filters.get("category"):
        cat_map = {
            "invoice": "Invoices",
            "contract": "Contracts",
            "agreement": "Agreements",
            "purchase order": "Purchase Orders",
            "training": "Training Records",
            "appraisal": "Appraisal Records",
            "robotics": "Robotics Documents",
            "design drawing": "Product Design Documents",
            "quality": "Quality Reports"
        }
        for k, v in cat_map.items():
            if k in q_lower:
                extracted_filters["category"] = v
                break

    if not extracted_filters.get("project_status"):
        status_map = {
            "ongoing": "In Progress",
            "in progress": "In Progress",
            "delayed": "Delayed",
            "overdue": "Delayed",
            "completed": "Completed",
            "on hold": "On Hold",
            "under review": "Under Review",
            "planning": "Planning",
            "not started": "Not Started"
        }
        for k, v in status_map.items():
            if k in q_lower:
                extracted_filters["project_status"] = v
                break

    sql = "SELECT * FROM files WHERE 1=1"
    params = []

    if extracted_filters.get("year"):
        sql += " AND (effective_year = ? OR doc_year = ?)"
        params.extend([extracted_filters["year"], extracted_filters["year"]])
    if extracted_filters.get("department"):
        sql += " AND department = ?"
        params.append(extracted_filters["department"])
    if extracted_filters.get("classification"):
        sql += " AND classification = ?"
        params.append(extracted_filters["classification"])
    if extracted_filters.get("format_category"):
        sql += " AND file_format = ?"
        params.append(extracted_filters["format_category"])
    if extracted_filters.get("backup_only"):
        sql += " AND is_backup_file = 1"
    if extracted_filters.get("category"):
        sql += " AND doc_category = ?"
        params.append(extracted_filters["category"])
    if extracted_filters.get("customer"):
        sql += " AND customer_name LIKE ?"
        params.append(f"%{extracted_filters['customer']}%")
    if extracted_filters.get("employee"):
        sql += " AND employee_name LIKE ?"
        params.append(f"%{extracted_filters['employee']}%")
    if extracted_filters.get("pc_name"):
        sql += " AND pc_name LIKE ?"
        params.append(f"%{extracted_filters['pc_name']}%")
    if extracted_filters.get("extensions"):
        placeholders = ",".join(["?"] * len(extracted_filters["extensions"]))
        sql += f" AND file_extension IN ({placeholders})"
        params.extend(extracted_filters["extensions"])
    elif extracted_filters.get("extension"):
        ext_val = extracted_filters["extension"].strip().lower()
        if not ext_val.startswith("."):
            ext_val = "." + ext_val
        sql += " AND file_extension = ?"
        params.append(ext_val)

    stop_phrases = {"find", "all", "show", "documents", "files", "from", "the", "belonging", "to", "and", "projects", "project", "backup", "modified", "date", "image", "video", "format"}
    tokens = [w for w in re.findall(r'[A-Za-z0-9_.-]{2,}', q) if w.lower() not in stop_phrases and not re.fullmatch(r'20[0-3]\d', w)]
    if extracted_filters.get("keyword"):
        tokens.append(extracted_filters["keyword"])

    if tokens and not any(k in extracted_filters for k in ["extensions", "category", "project_status", "backup_only"]):
        kw_clauses = []
        for t in tokens[:4]:
            kw_clauses.append("(file_name LIKE ? OR file_path LIKE ? OR customer_name LIKE ? OR extracted_text LIKE ? OR keywords LIKE ? OR creation_software_version LIKE ?)")
            like_val = f"%{t}%"
            params.extend([like_val, like_val, like_val, like_val, like_val, like_val])
        sql += " AND (" + " OR ".join(kw_clauses) + ")"

    sql += " ORDER BY modified_date DESC LIMIT 200"

    conn = db.get_conn()
    files = [dict(r) for r in conn.execute(sql, params).fetchall()]

    proj_sql = "SELECT * FROM projects WHERE 1=1"
    proj_params = []
    if extracted_filters.get("project_status"):
        proj_sql += " AND status = ?"
        proj_params.append(extracted_filters["project_status"])
    if extracted_filters.get("department"):
        proj_sql += " AND department = ?"
        proj_params.append(extracted_filters["department"])
    if extracted_filters.get("year"):
        proj_sql += " AND project_year = ?"
        proj_params.append(extracted_filters["year"])
    if extracted_filters.get("customer"):
        proj_sql += " AND customer_name LIKE ?"
        proj_params.append(f"%{extracted_filters['customer']}%")

    projects = [dict(r) for r in conn.execute(proj_sql + " ORDER BY id DESC LIMIT 100", proj_params).fetchall()]

    return {
        "applied_filters": extracted_filters,
        "files": files,
        "projects": projects
    }
