import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "sei_enterprise.db"
LOG_PATH = BASE_DIR / "sei_scanner.log"

PC_NAME = socket.gethostname()

USER_HOME = Path.home()
DEFAULT_SCAN_PATHS = [
    str(USER_HOME / "Desktop"),
    str(USER_HOME / "Documents"),
    str(USER_HOME / "Downloads"),
]

EXCLUDED_DIRS = {
    "windows", "program files", "program files (x86)", "programdata",
    "appdata", "$recycle.bin", "system volume information", "recovery",
    "perflogs", "msocache", "intel", "amd", "nvidia", "node_modules",
    ".git", "__pycache__", "venv", ".venv", "site-packages"
}

EXCLUDED_EXTENSIONS = {
    ".exe", ".dll", ".sys", ".msi", ".bat", ".cmd", ".ps1", ".vbs",
    ".scr", ".com", ".drv", ".ocx", ".cpl", ".inf", ".reg", ".lnk", ".tmp"
}

FORMAT_CATEGORIES = {
    "Document": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt", ".ppt", ".pptx", ".rtf", ".odt"},
    "Image": {".jpg", ".jpeg", ".png", ".heic", ".bmp", ".tiff", ".webp"},
    "Audio/Video": {".mp3", ".mp4", ".wav", ".avi", ".mov", ".mkv", ".aac", ".flac"},
    "Engineering/CAD": {".prt", ".step", ".stp", ".iges", ".igs", ".asm", ".sldprt", ".sldasm", ".dwg", ".dxf", ".catpart", ".stl"},
    "Robotics/AI": {".urdf", ".xacro", ".bag", ".ros", ".onnx", ".pt", ".pth", ".h5", ".pb", ".tflite", ".ipynb", ".py", ".cpp", ".ino"}
}

DEFAULT_DEPARTMENTS = {
    "HR": ["resume", "curriculum vitae", "appraisal", "kpi", "training", "onboarding", "leave", "payroll", "employee", "recruitment", "induction", "skill matrix", "hr policy"],
    "Production": ["production", "batch", "shift", "manufacturing", "machine", "line output", "oee", "work order", "shop floor", "fabrication", "cycle time"],
    "Accounts": ["invoice", "gst", "tax", "ledger", "balance sheet", "profit and loss", "p&l", "audit", "payment", "receipt", "voucher", "credit note", "debit note", "remittance"],
    "Purchase": ["purchase order", "po number", "rfq", "quotation", "vendor", "supplier", "procurement", "bid", "tender", "rate contract"],
    "Stores": ["grn", "goods receipt", "inventory", "stock", "warehouse", "material issue", "bin card", "dispatch", "packing list", "eway bill", "store"],
    "Marketing": ["brochure", "campaign", "lead", "market research", "proposal", "branding", "catalog", "advertisement", "client pitch", "social media"],
    "Assembly": ["assembly", "sub-assembly", "bom", "bill of materials", "torque", "wiring harness", "integration", "fitment", "line assembly"],
    "Testing & Quality": ["quality", "inspection", "ncr", "non-conformance", "calibration", "iso", "test report", "qc", "qa", "hardness", "tolerance", "validation", "fai"],
    "NPD": ["npd", "new product development", "prototype", "r&d", "research and development", "design drawing", "ecn", "engineering change", "feasibility", "concept design", "dfmea", "product specification"]
}

PERSONAL_KEYWORDS = [
    "aadhaar", "pan card", "passport", "driving license", "personal", "resume",
    "marksheet", "degree certificate", "bank statement", "medical", "prescription",
    "family", "wedding", "vacation", "electricity bill", "rent agreement", "biodata"
]

COMPANY_KEYWORDS = [
    "pvt ltd", "private limited", "inc", "corp", "invoice", "purchase order",
    "quotation", "work order", "bom", "quality", "inspection", "npd", "project",
    "confidential", "proprietary", "agreement", "nda", "employee id", "department"
]

PROJECT_STATUSES = [
    "Not Started", "Planning", "In Progress", "Under Review",
    "On Hold", "Delayed", "Completed", "Cancelled", "Needs Verification"
]
