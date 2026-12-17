import sqlite3
import threading
from pathlib import Path
from config import DB_PATH, DEFAULT_DEPARTMENTS

class DatabaseManager:
    _local = threading.local()

    def __init__(self, db_path=DB_PATH):
        self.db_path = Path(db_path) if not isinstance(db_path, Path) else db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def get_conn(self):
        if not hasattr(self._local, "conn") or self._local.conn is None:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            self._local.conn = conn
        return self._local.conn

    def _ensure_column(self, conn, table, column, col_type):
        existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type};")

    def init_db(self):
        conn = self.get_conn()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT NOT NULL,
            file_extension TEXT,
            file_format TEXT,
            file_size INTEGER,
            created_date TEXT,
            modified_date TEXT,
            accessed_date TEXT,
            is_backup_file INTEGER DEFAULT 0,
            backup_source_label TEXT,
            creation_software_version TEXT,
            file_path TEXT UNIQUE NOT NULL,
            pc_name TEXT,
            sha256_hash TEXT,
            classification TEXT DEFAULT 'Needs Verification',
            department TEXT DEFAULT 'Needs Verification',
            customer_name TEXT DEFAULT 'Unknown',
            employee_name TEXT DEFAULT 'Unknown',
            doc_category TEXT DEFAULT 'Other Documents',
            doc_type TEXT DEFAULT 'General',
            doc_title TEXT,
            doc_date TEXT,
            doc_year TEXT DEFAULT 'Unknown',
            effective_year TEXT DEFAULT 'Unknown',
            invoice_no TEXT,
            contract_no TEXT,
            po_no TEXT,
            keywords TEXT,
            extracted_text TEXT,
            status TEXT DEFAULT 'Processed',
            failure_reason TEXT,
            unrecognized_type TEXT,
            manual_verified INTEGER DEFAULT 0,
            last_scanned TEXT
        )
        """)

        self._ensure_column(conn, "files", "accessed_date", "TEXT")
        self._ensure_column(conn, "files", "is_backup_file", "INTEGER DEFAULT 0")
        self._ensure_column(conn, "files", "backup_source_label", "TEXT")
        self._ensure_column(conn, "files", "creation_software_version", "TEXT")
        self._ensure_column(conn, "files", "effective_year", "TEXT DEFAULT 'Unknown'")

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            keywords TEXT NOT NULL
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS employee_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            employee_name TEXT NOT NULL,
            department TEXT DEFAULT 'Unknown',
            record_type TEXT NOT NULL,
            record_year TEXT DEFAULT 'Unknown',
            record_date TEXT,
            technical_skills TEXT,
            non_technical_skills TEXT,
            training_topic TEXT,
            appraisal_notes TEXT,
            completeness_status TEXT DEFAULT 'Complete',
            FOREIGN KEY(file_id) REFERENCES files(id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_code TEXT UNIQUE NOT NULL,
            project_name TEXT NOT NULL,
            customer_name TEXT DEFAULT 'Unknown',
            department TEXT DEFAULT 'Needs Verification',
            project_manager TEXT DEFAULT 'Unknown',
            start_date TEXT,
            expected_end_date TEXT,
            actual_end_date TEXT,
            project_year TEXT DEFAULT 'Unknown',
            category TEXT DEFAULT 'General Engineering',
            description TEXT,
            status TEXT DEFAULT 'Needs Verification',
            progress_pct INTEGER DEFAULT 0,
            milestones TEXT
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS project_documents (
            project_id INTEGER,
            file_id INTEGER,
            PRIMARY KEY (project_id, file_id),
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY(file_id) REFERENCES files(id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS project_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            old_status TEXT,
            new_status TEXT,
            updated_by TEXT,
            updated_at TEXT,
            notes TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS similarity_pairs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id_1 INTEGER,
            file_id_2 INTEGER,
            similarity_score REAL,
            match_type TEXT,
            FOREIGN KEY(file_id_1) REFERENCES files(id) ON DELETE CASCADE,
            FOREIGN KEY(file_id_2) REFERENCES files(id) ON DELETE CASCADE
        )
        """)

        for dept, kw_list in DEFAULT_DEPARTMENTS.items():
            cursor.execute(
                "INSERT OR IGNORE INTO departments (name, keywords) VALUES (?, ?)",
                (dept, ",".join(kw_list))
            )

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_hash ON files(sha256_hash);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_dept ON files(department);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_year ON files(doc_year);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_eff_year ON files(effective_year);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_cust ON files(customer_name);")
        conn.commit()

    def get_departments_dict(self):
        conn = self.get_conn()
        rows = conn.execute("SELECT name, keywords FROM departments").fetchall()
        return {r["name"]: [k.strip() for k in r["keywords"].split(",") if k.strip()] for r in rows}

db = DatabaseManager()
