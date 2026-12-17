import re
from pathlib import Path

def extract_backup_info(file_path: str, file_name: str, created_date: str, modified_date: str) -> dict:
    path_lower = file_path.lower()
    name_lower = file_name.lower()
    is_backup = (
        "backup" in path_lower
        or "recovery" in path_lower
        or "bak" in name_lower
        or file_name.lower().endswith(".bak")
    )

    embedded_date = None
    m8 = re.search(r'(?<!\d)(20[0-2]\d)(0[1-9]|1[0-2])([0-2]\d|3[01])(?!\d)', file_name)
    if m8:
        embedded_date = f"{m8.group(1)}-{m8.group(2)}-{m8.group(3)}"
    else:
        m_iso = re.search(r'\b(20[0-2]\d[-/.](?:0?[1-9]|1[0-2])[-/.](?:0?[1-9]|[12]\d|3[01]))\b', file_name)
        if m_iso:
            embedded_date = m_iso.group(1).replace("/", "-").replace(".", "-")

    created_dt_only = created_date.split(" ")[0] if created_date else ""
    modified_dt_only = modified_date.split(" ")[0] if modified_date else ""

    date_mismatch = False
    if is_backup and created_dt_only and modified_dt_only and created_dt_only > modified_dt_only:
        date_mismatch = True

    backup_label = None
    if is_backup:
        parts = ["Backup/Recovery File"]
        if embedded_date:
            parts.append(f"Embedded Date: {embedded_date}")
        if modified_dt_only:
            parts.append(f"Modified: {modified_dt_only}")
        if date_mismatch:
            parts.append("Created date differs from original Modified date")
        backup_label = " | ".join(parts)

    return {
        "is_backup_file": 1 if is_backup else 0,
        "backup_source_label": backup_label,
        "embedded_date": embedded_date,
        "date_mismatch": date_mismatch
    }

def extract_entities(file_name: str, text: str, modified_date: str, format_category: str, file_path: str = "", created_date: str = "") -> dict:
    combined = f"{file_name}\n{text}"
    text_lower = combined.lower()
    backup_info = extract_backup_info(file_path, file_name, created_date, modified_date)

    lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 3]
    doc_title = lines[0][:120] if lines else Path(file_name).stem

    date_match = re.search(r'\b(20[1-3]\d[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]20[1-3]\d)\b', combined)
    if date_match:
        doc_date = date_match.group(1)
    elif backup_info["embedded_date"]:
        doc_date = backup_info["embedded_date"]
    else:
        doc_date = "Unknown"

    year_match = re.search(r'\b(20[1-3]\d)\b', combined)
    if backup_info["is_backup_file"] and backup_info["embedded_date"]:
        doc_year = backup_info["embedded_date"][:4]
    elif backup_info["is_backup_file"] and backup_info["date_mismatch"] and modified_date and len(modified_date) >= 4:
        doc_year = modified_date[:4]
    elif year_match:
        doc_year = year_match.group(1)
    elif modified_date and len(modified_date) >= 4:
        doc_year = modified_date[:4]
    else:
        doc_year = "Unknown"

    if modified_date and len(modified_date) >= 4 and modified_date[:4].isdigit():
        effective_year = modified_date[:4]
    elif doc_year != "Unknown":
        effective_year = doc_year
    else:
        effective_year = "Unknown"

    inv_match = re.search(r'(?:invoice|inv)\s*(?:no|number|#|:)?\s*[:#-]?\s*([A-Z0-9/-]{4,20})', combined, re.I)
    po_match = re.search(r'(?:purchase\s*order|p\.?o\.?)\s*(?:no|number|#|:)?\s*[:#-]?\s*([A-Z0-9/-]{4,20})', combined, re.I)
    contract_match = re.search(r'(?:contract|agreement)\s*(?:no|number|id|#|:)?\s*[:#-]?\s*([A-Z0-9/-]{4,20})', combined, re.I)

    invoice_no = inv_match.group(1).strip() if inv_match else None
    po_no = po_match.group(1).strip() if po_match else None
    contract_no = contract_match.group(1).strip() if contract_match else None

    cust_match = re.search(
        r'(?:customer|client|billed\s*to|sold\s*to|account)\s*(?:name)?\s*[:|-]\s*([A-Za-z0-9 &.,()-]{3,60})',
        text, re.I
    )
    if cust_match:
        customer_name = cust_match.group(1).strip().splitlines()[0][:50]
    else:
        corp_match = re.search(r'\b([A-Z][A-Za-z0-9& ]{2,35}(?:Pvt\.?\s*Ltd\.?|Private\s*Limited|Ltd\.?|Inc\.?|Corp\.?|Industries|Technologies|Systems|Company))\b', text)
        customer_name = corp_match.group(1).strip() if corp_match else "Unknown"

    emp_match = re.search(
        r'(?:employee\s*name|appraisee|trainee|prepared\s*by|engineer|staff\s*name)\s*[:|-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})',
        text
    )
    employee_name = emp_match.group(1).strip() if emp_match else "Unknown"

    doc_category = "Other Documents"
    doc_type = "General Document"

    if format_category == "Image":
        doc_category = "Media - Images"
        doc_type = f"Image ({Path(file_name).suffix.lower() or 'img'})"
    elif format_category == "Audio/Video":
        doc_category = "Media - Audio/Video"
        doc_type = f"Video/Audio ({Path(file_name).suffix.lower() or 'media'})"
    elif format_category == "Engineering/CAD":
        doc_category = "Engineering Documents"
        doc_type = "CAD / Mechanical Design"
    elif format_category == "Robotics/AI":
        if any(k in text_lower for k in ["urdf", "ros", "kinematics", "actuator", "lidar", "robotics"]):
            doc_category = "Robotics Documents"
            doc_type = "Robotics System File"
        else:
            doc_category = "AI Project Documents"
            doc_type = "AI / ML Model & Code"
    elif invoice_no or "invoice" in text_lower or "tax invoice" in text_lower:
        doc_category = "Invoices"
        doc_type = "Tax / Commercial Invoice"
    elif po_no or "purchase order" in text_lower:
        doc_category = "Purchase Orders"
        doc_type = "Purchase Order"
    elif contract_no or "agreement" in text_lower or "nda" in text_lower:
        doc_category = "Agreements" if "agreement" in text_lower else "Contracts"
        doc_type = "Legal / Commercial Contract"
    elif "appraisal" in text_lower or "performance review" in text_lower:
        doc_category = "Appraisal Records"
        doc_type = "Employee Appraisal"
    elif "training" in text_lower or "skill matrix" in text_lower or "certification" in text_lower:
        doc_category = "Training Records"
        doc_type = "Training / Skill Record"
    elif any(k in text_lower for k in ["npd", "new product development", "prototype", "ecn", "engineering change"]):
        doc_category = "NPD Documents"
        doc_type = "NPD Engineering Record"
    elif any(k in text_lower for k in ["design drawing", "product design", "specification", "bom"]):
        doc_category = "Product Design Documents"
        doc_type = "Design Specification / BOM"
    elif any(k in text_lower for k in ["quality", "inspection", "test report", "ncr", "calibration"]):
        doc_category = "Quality Reports"
        doc_type = "QA/QC Inspection Report"
    elif any(k in text_lower for k in ["production", "shift report", "oee", "batch"]):
        doc_category = "Production Reports"
        doc_type = "Production Log / Report"
    elif any(k in text_lower for k in ["balance sheet", "profit and loss", "financial statement", "ledger"]):
        doc_category = "Financial Statements"
        doc_type = "Financial Statement"
    elif "report" in text_lower:
        doc_category = "Reports"
        doc_type = "Operational Report"

    if backup_info["is_backup_file"]:
        doc_type = f"{doc_type} [Backup]"

    found_kw = []
    candidate_terms = [
        "npd", "prototype", "robotics", "ai", "cad", "step", "prt", "invoice", "purchase order",
        "contract", "quality", "inspection", "assembly", "production", "training", "appraisal",
        "skill matrix", "bom", "ecn", "iso", "calibration", "milestone", "backup", "mp4", "jpg", "png"
    ]
    for term in candidate_terms:
        if term in text_lower:
            found_kw.append(term.upper())

    return {
        "doc_title": doc_title,
        "doc_date": doc_date,
        "doc_year": doc_year,
        "effective_year": effective_year,
        "is_backup_file": backup_info["is_backup_file"],
        "backup_source_label": backup_info["backup_source_label"],
        "customer_name": customer_name,
        "employee_name": employee_name,
        "doc_category": doc_category,
        "doc_type": doc_type,
        "invoice_no": invoice_no,
        "contract_no": contract_no,
        "po_no": po_no,
        "keywords": ", ".join(found_kw)
    }
