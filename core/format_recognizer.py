from pathlib import Path
from config import FORMAT_CATEGORIES

def recognize_format(file_path: str) -> dict:
    p = Path(file_path)
    ext = p.suffix.lower()
    for category, extensions in FORMAT_CATEGORIES.items():
        if ext in extensions:
            return {
                "extension": ext if ext else "No Extension",
                "format_category": category,
                "is_supported_content": category in {"Document", "Image", "Robotics/AI"} or ext in {".step", ".stp", ".iges", ".igs", ".dxf"}
            }
    return {
        "extension": ext if ext else "No Extension",
        "format_category": "Unsupported/Proprietary",
        "is_supported_content": False
    }
