import os
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from config import EXCLUDED_DIRS, EXCLUDED_EXTENSIONS, PC_NAME, LOG_PATH
from database.db_manager import db
from core.format_recognizer import recognize_format
from core.extractor import extract_content
from core.entity_extractor import extract_entities
from core.classifier import classify_document
from core.hr_engine import process_hr_records
from core.project_tracker import extract_and_link_project
from core.similarity_engine import compute_similarities

logging.basicConfig(
    filename=str(LOG_PATH),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

class EnterpriseScanner:
    def __init__(self):
        self.is_scanning = False
        self.stats = {"scanned": 0, "processed": 0, "unrecognized": 0, "skipped": 0, "current_file": ""}

    def scan_directories(self, target_paths: list[str]):
        if self.is_scanning:
            return {"status": "already_running"}

        self.is_scanning = True
        self.stats = {"scanned": 0, "processed": 0, "unrecognized": 0, "skipped": 0, "current_file": ""}
        conn = db.get_conn()

        try:
            for root_target in target_paths:
                if not os.path.exists(root_target):
                    logging.warning(f"Target path does not exist: {root_target}")
                    continue

                for dirpath, dirnames, filenames in os.walk(root_target, topdown=True):
                    dirnames[:] = [
                        d for d in dirnames
                        if d.lower() not in EXCLUDED_DIRS and not d.startswith(".") and not d.startswith("$")
                    ]

                    for fname in filenames:
                        full_path = os.path.join(dirpath, fname)
                        ext = Path(fname).suffix.lower()

                        if ext in EXCLUDED_EXTENSIONS or fname.startswith("~$"):
                            self.stats["skipped"] += 1
                            continue

                        self.stats["scanned"] += 1
                        self.stats["current_file"] = fname

                        try:
                            stat = os.stat(full_path)
                            file_size = stat.st_size
                            created_dt = datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S")
                            modified_dt = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                            accessed_dt = datetime.fromtimestamp(stat.st_atime).strftime("%Y-%m-%d %H:%M:%S")
                            sha256_hash = compute_sha256(full_path)

                            existing = conn.execute(
                                "SELECT id, sha256_hash, modified_date, manual_verified FROM files WHERE file_path = ?",
                                (full_path,)
                            ).fetchone()

                            fmt_info = recognize_format(full_path)
                            ext_res = extract_content(full_path, fmt_info["extension"], fmt_info["format_category"])
                            entities = extract_entities(
                                fname, ext_res["text"], modified_dt, fmt_info["format_category"],
                                file_path=full_path, created_date=created_dt
                            )
                            class_res = classify_document(full_path, fname, ext_res["text"], fmt_info["format_category"], entities)
                            sw_version = ext_res.get("software_version", "Unknown Software Version")

                            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                            if existing:
                                conn.execute("""
                                    UPDATE files SET
                                        file_size=?, created_date=?, modified_date=?, accessed_date=?,
                                        is_backup_file=?, backup_source_label=?, creation_software_version=?,
                                        sha256_hash=?,
                                        classification=CASE WHEN manual_verified=1 THEN classification ELSE ? END,
                                        department=CASE WHEN manual_verified=1 THEN department ELSE ? END,
                                        customer_name=?, employee_name=?, doc_category=?, doc_type=?,
                                        doc_title=?, doc_date=?, doc_year=?, effective_year=?,
                                        invoice_no=?, contract_no=?, po_no=?, keywords=?, extracted_text=?,
                                        status=?, failure_reason=?, unrecognized_type=?, last_scanned=?
                                    WHERE id=?
                                """, (
                                    file_size, created_dt, modified_dt, accessed_dt,
                                    entities["is_backup_file"], entities["backup_source_label"], sw_version,
                                    sha256_hash,
                                    class_res["classification"], class_res["department"],
                                    entities["customer_name"], entities["employee_name"],
                                    entities["doc_category"], entities["doc_type"],
                                    entities["doc_title"], entities["doc_date"], entities["doc_year"],
                                    entities["effective_year"],
                                    entities["invoice_no"], entities["contract_no"], entities["po_no"],
                                    entities["keywords"], ext_res["text"], ext_res["status"],
                                    ext_res["failure_reason"], ext_res["unrecognized_type"],
                                    now_str, existing["id"]
                                ))
                                file_id = existing["id"]
                            else:
                                cur = conn.execute("""
                                    INSERT INTO files (
                                        file_name, file_extension, file_format, file_size,
                                        created_date, modified_date, accessed_date,
                                        is_backup_file, backup_source_label, creation_software_version,
                                        file_path, pc_name, sha256_hash,
                                        classification, department, customer_name, employee_name,
                                        doc_category, doc_type, doc_title, doc_date, doc_year, effective_year,
                                        invoice_no, contract_no, po_no, keywords, extracted_text,
                                        status, failure_reason, unrecognized_type, last_scanned
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """, (
                                    fname, fmt_info["extension"], fmt_info["format_category"], file_size,
                                    created_dt, modified_dt, accessed_dt,
                                    entities["is_backup_file"], entities["backup_source_label"], sw_version,
                                    full_path, PC_NAME, sha256_hash,
                                    class_res["classification"], class_res["department"],
                                    entities["customer_name"], entities["employee_name"],
                                    entities["doc_category"], entities["doc_type"],
                                    entities["doc_title"], entities["doc_date"], entities["doc_year"],
                                    entities["effective_year"],
                                    entities["invoice_no"], entities["contract_no"], entities["po_no"],
                                    entities["keywords"], ext_res["text"], ext_res["status"],
                                    ext_res["failure_reason"], ext_res["unrecognized_type"], now_str
                                ))
                                file_id = cur.lastrowid

                            conn.commit()

                            if ext_res["status"] == "Processed":
                                self.stats["processed"] += 1
                                if class_res["classification"] != "Personal":
                                    process_hr_records(file_id, fname, ext_res["text"], entities, class_res["department"])
                                    extract_and_link_project(file_id, fname, ext_res["text"], entities, class_res["department"])
                            else:
                                self.stats["unrecognized"] += 1

                        except Exception as file_err:
                            logging.error(f"Error scanning {full_path}: {file_err}")
                            self.stats["unrecognized"] += 1

            compute_similarities()
            logging.info(f"Scan complete: {self.stats}")
        finally:
            self.is_scanning = False

scanner = EnterpriseScanner()
