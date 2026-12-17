import os
import re
from pypdf import PdfReader
import docx
import openpyxl

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

MAX_TEXT_CHARS = 50000

def detect_creation_software_version(file_path: str, ext: str, format_category: str) -> str:
    ext = ext.lower()
    try:
        if ext == ".pdf":
            reader = PdfReader(file_path)
            meta = reader.metadata or {}
            creator = str(meta.get("/Creator") or "").strip()
            producer = str(meta.get("/Producer") or "").strip()
            parts = [p for p in [creator, producer] if p]
            if parts:
                return " | ".join(parts)[:120]
            return "PDF Generator Unknown"

        if ext == ".docx":
            doc = docx.Document(file_path)
            app_name = str(doc.core_properties.author or "").strip()
            subject = str(doc.core_properties.subject or "").strip()
            if app_name or subject:
                return f"Microsoft Word ({app_name or subject})"[:120]
            return "Microsoft Word (.docx)"

        if ext == ".xlsx":
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            creator = str(wb.properties.creator or "").strip()
            wb.close()
            return f"Spreadsheet / Excel ({creator})"[:120] if creator else "Excel / Spreadsheet (.xlsx)"

        if ext in {".step", ".stp", ".iges", ".igs"}:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                header = "".join([next(f, "") for _ in range(40)])
            m = re.search(r"FILE_NAME\s*\(\s*'[^']*'\s*,\s*'[^']*'\s*,\s*\(\s*'([^']*)'", header, re.I)
            if m and m.group(1).strip():
                return f"CAD STEP ({m.group(1).strip()})"[:120]
            return f"CAD Exchange ({ext.upper()})"

        if format_category == "Image" and ext in {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"}:
            try:
                from PIL import Image
                with Image.open(file_path) as img:
                    info = img.info or {}
                    sw = str(info.get("Software") or info.get("software") or "").strip()
                    if sw:
                        return f"Image Software: {sw}"[:120]
            except Exception:
                pass
            return f"Image Format ({ext.upper()})"

        if format_category == "Audio/Video":
            return f"Media Container ({ext.upper()})"

        if format_category == "Engineering/CAD":
            return f"Engineering CAD ({ext.upper()})"

        if format_category == "Robotics/AI":
            return f"Robotics / AI File ({ext.upper()})"

        return "Unknown Software Version"
    except Exception:
        return "Unknown Software Version"

def extract_content(file_path: str, ext: str, format_category: str) -> dict:
    ext = ext.lower()
    software_version = detect_creation_software_version(file_path, ext, format_category)
    try:
        if not os.access(file_path, os.R_OK):
            return {
                "text": "",
                "software_version": software_version,
                "status": "Unrecognized",
                "failure_reason": "Access Denied / Permission Restricted",
                "unrecognized_type": "Inaccessible"
            }

        if ext == ".pdf":
            reader = PdfReader(file_path)
            pages_text = []
            for page in reader.pages[:30]:
                t = page.extract_text()
                if t:
                    pages_text.append(t)
            full_text = "\n".join(pages_text).strip()
            if not full_text:
                return {
                    "text": "",
                    "software_version": software_version,
                    "status": "Unrecognized",
                    "failure_reason": "Scanned PDF without embedded text layer (OCR required)",
                    "unrecognized_type": "Unsupported"
                }
            return {"text": full_text[:MAX_TEXT_CHARS], "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}

        elif ext == ".docx":
            doc = docx.Document(file_path)
            lines = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    lines.append(" | ".join(cell.text.strip() for cell in row.cells))
            return {"text": "\n".join(lines)[:MAX_TEXT_CHARS], "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}

        elif ext == ".xlsx":
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            lines = []
            for sheet in wb.sheetnames[:10]:
                ws = wb[sheet]
                lines.append(f"--- Sheet: {sheet} ---")
                for row in list(ws.iter_rows(values_only=True))[:500]:
                    row_vals = [str(v) for v in row if v is not None]
                    if row_vals:
                        lines.append(" | ".join(row_vals))
            wb.close()
            return {"text": "\n".join(lines)[:MAX_TEXT_CHARS], "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}

        elif ext in {".txt", ".csv", ".py", ".cpp", ".ino", ".urdf", ".xacro", ".ipynb", ".step", ".stp", ".iges", ".igs", ".dxf"}:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                if ext in {".step", ".stp", ".iges", ".igs"}:
                    header_lines = [next(f, "") for _ in range(80)]
                    text = "".join(header_lines)
                else:
                    text = f.read(MAX_TEXT_CHARS)
            return {"text": text.strip(), "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}

        elif format_category == "Image":
            if OCR_AVAILABLE and ext in {".jpg", ".jpeg", ".png", ".bmp", ".tiff"}:
                try:
                    img = Image.open(file_path)
                    ocr_text = pytesseract.image_to_string(img).strip()
                    return {"text": ocr_text[:MAX_TEXT_CHARS], "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}
                except Exception:
                    return {"text": "", "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}
            return {"text": "", "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}

        elif format_category in {"Engineering/CAD", "Audio/Video"}:
            return {"text": "", "software_version": software_version, "status": "Processed", "failure_reason": None, "unrecognized_type": None}

        else:
            return {
                "text": "",
                "software_version": software_version,
                "status": "Unrecognized",
                "failure_reason": f"Unsupported or proprietary binary format ({ext})",
                "unrecognized_type": "Unsupported"
            }

    except PermissionError:
        return {
            "text": "",
            "software_version": software_version,
            "status": "Unrecognized",
            "failure_reason": "File locked by another process or Permission Denied",
            "unrecognized_type": "Inaccessible"
        }
    except Exception as e:
        return {
            "text": "",
            "software_version": software_version,
            "status": "Unrecognized",
            "failure_reason": f"Corrupted or unreadable structure: {str(e)[:120]}",
            "unrecognized_type": "Corrupted"
        }
