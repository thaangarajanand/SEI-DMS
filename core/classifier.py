from config import PERSONAL_KEYWORDS, COMPANY_KEYWORDS
from database.db_manager import db

def classify_document(file_path: str, file_name: str, text: str, format_category: str, entities: dict) -> dict:
    path_lower = file_path.lower()
    content_lower = f"{file_name} {text}".lower()

    personal_score = 0.0
    company_score = 0.0

    if format_category in {"Engineering/CAD", "Robotics/AI"}:
        company_score += 3.5

    if entities.get("invoice_no") or entities.get("po_no") or entities.get("contract_no"):
        company_score += 4.0
    if entities.get("customer_name") not in (None, "Unknown"):
        company_score += 2.5

    for kw in PERSONAL_KEYWORDS:
        if kw in path_lower:
            personal_score += 1.5
        if kw in content_lower:
            personal_score += 2.0

    for kw in COMPANY_KEYWORDS:
        if kw in path_lower:
            company_score += 1.5
        if kw in content_lower:
            company_score += 2.0

    if personal_score >= 2.0 and personal_score > company_score + 1.0:
        classification = "Personal"
    elif company_score >= 2.0 and company_score > personal_score + 1.0:
        classification = "Company"
    else:
        classification = "Needs Verification"

    departments_dict = db.get_departments_dict()
    dept_scores = {}

    for dept, kw_list in departments_dict.items():
        score = 0.0
        for kw in kw_list:
            if kw in path_lower:
                score += 1.5
            if kw in content_lower:
                score += 2.0
        if score > 0:
            dept_scores[dept] = score

    if format_category in {"Engineering/CAD", "Robotics/AI"} and "NPD" not in dept_scores:
        dept_scores["NPD"] = 2.0

    if classification == "Personal":
        department = "Personal (N/A)"
    elif dept_scores:
        best_dept, best_score = max(dept_scores.items(), key=lambda x: x[1])
        department = best_dept if best_score >= 2.0 else "Needs Verification"
    else:
        department = "Needs Verification"

    return {
        "classification": classification,
        "department": department
    }
