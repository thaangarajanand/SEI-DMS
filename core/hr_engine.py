import re
from database.db_manager import db

TECH_SKILLS_VOCAB = [
    "python", "c++", "ros", "solidworks", "autocad", "creo", "catia", "plc", "scada",
    "matlab", "sql", "machine learning", "deep learning", "opencv", "cnc", "gd&t",
    "lean manufacturing", "six sigma", "iso 9001", "fmea", "pcb design", "embedded c"
]

SOFT_SKILLS_VOCAB = [
    "leadership", "project management", "communication", "teamwork", "problem solving",
    "time management", "negotiation", "mentoring", "agile", "presentation"
]

def process_hr_records(file_id: int, file_name: str, text: str, entities: dict, department: str):
    combined = f"{file_name}\n{text}"
    lower_text = combined.lower()
    emp_name = entities.get("employee_name", "Unknown")
    doc_year = entities.get("doc_year", "Unknown")
    doc_date = entities.get("doc_date", "Unknown")

    is_skill = "skill matrix" in lower_text or "competency matrix" in lower_text or "skills" in lower_text
    is_training = "training" in lower_text or "workshop" in lower_text or "certification" in lower_text
    is_appraisal = "appraisal" in lower_text or "performance review" in lower_text or "annual review" in lower_text

    if not (is_skill or is_training or is_appraisal):
        return

    conn = db.get_conn()
    conn.execute("DELETE FROM employee_records WHERE file_id = ?", (file_id,))

    found_tech = [s.upper() for s in TECH_SKILLS_VOCAB if s in lower_text]
    found_soft = [s.title() for s in SOFT_SKILLS_VOCAB if s in lower_text]

    completeness = "Complete"
    if emp_name == "Unknown" or doc_year == "Unknown":
        completeness = "Missing/Outdated Info"

    if is_skill:
        conn.execute("""
            INSERT INTO employee_records (
                file_id, employee_name, department, record_type, record_year, record_date,
                technical_skills, non_technical_skills, completeness_status
            ) VALUES (?, ?, ?, 'Skill Matrix', ?, ?, ?, ?, ?)
        """, (
            file_id, emp_name, department, doc_year, doc_date,
            ", ".join(found_tech) if found_tech else "None Detected",
            ", ".join(found_soft) if found_soft else "None Detected",
            completeness
        ))

    if is_training:
        topic_match = re.search(r'(?:training\s*(?:on|topic|program)|course)\s*[:|-]\s*([^\n]{4,70})', combined, re.I)
        topic = topic_match.group(1).strip() if topic_match else entities.get("doc_title", "General Training")
        conn.execute("""
            INSERT INTO employee_records (
                file_id, employee_name, department, record_type, record_year, record_date,
                technical_skills, training_topic, completeness_status
            ) VALUES (?, ?, ?, 'Training', ?, ?, ?, ?, ?)
        """, (
            file_id, emp_name, department, doc_year, doc_date,
            ", ".join(found_tech), topic, completeness
        ))

    if is_appraisal:
        notes_match = re.search(r'(?:remarks|summary|feedback|comments)\s*[:|-]\s*([^\n]{5,150})', combined, re.I)
        notes = notes_match.group(1).strip() if notes_match else "Appraisal document archived (Manual score review required)"
        conn.execute("""
            INSERT INTO employee_records (
                file_id, employee_name, department, record_type, record_year, record_date,
                appraisal_notes, completeness_status
            ) VALUES (?, ?, ?, 'Appraisal', ?, ?, ?, ?)
        """, (file_id, emp_name, department, doc_year, doc_date, notes, completeness))

    conn.commit()
