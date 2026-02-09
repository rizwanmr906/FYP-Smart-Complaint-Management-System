# Smart Complaint Management System — DB & Auth Setup

Quick steps to set up the database and run the app locally.

1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. (Optional but recommended) Set a secure secret key:

```powershell
$env:SECRET_KEY = "change-this-to-a-secure-random-value"
# on Linux/macOS: export SECRET_KEY="..."
```

3. Create the database (this avoids loading the large ML model):

```bash
python create_db.py
```

4. Run the app:

```bash
python app.py
```

Notes:
- The app loads the ML model on startup; expect additional memory and startup time.
- For production, set `SESSION_COOKIE_SECURE=True` and run behind HTTPS.
- Consider using Flask-Migrate for schema migrations in more complex deployments.
