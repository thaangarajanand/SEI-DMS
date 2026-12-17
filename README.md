# SEI Smart Document Intelligence & Enterprise File Management System

Local-first Windows Enterprise Document Intelligence & File Management System built with Python, Flask, SQLite, and Scikit-Learn.

## Setup & Installation (Windows)

1. Open the `sei_doc_intelligence` folder in **VS Code**.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   .\venv\Scripts\activate
   ```
3. Install dependencies:
   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```
4. Run unit & integration tests:
   ```powershell
   python -m unittest discover -s tests
   ```
5. Start the web application:
   ```powershell
   python app.py
   ```
6. Open `http://127.0.0.1:5050` in your browser.
