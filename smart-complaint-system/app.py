from flask import Flask, render_template, request, redirect, url_for
from datetime import datetime
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from pathlib import Path
import os

# App configuration and extensions
from config import Config
from extensions import db, login_manager, csrf
from flask_login import login_user, logout_user, login_required, current_user


app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
login_manager.init_app(app)
csrf.init_app(app)
login_manager.login_view = 'login'

# -------------------------------
# Load AI Model ONCE (IMPORTANT)
# -------------------------------

BASE_DIR = Path(__file__).resolve().parent
# assume the model folder sits next to this app folder: ../xlmr_final_model
MODEL_DIR = BASE_DIR.parent / "xlmr_final_model"

if not MODEL_DIR.exists():
    raise FileNotFoundError(f"Model folder not found at {MODEL_DIR}.\nPut your tokenizer/config/model files in that folder.")

# load tokenizer and model from local folder to avoid HF hub repo-id validation
tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), local_files_only=True)
model = AutoModelForSequenceClassification.from_pretrained(str(MODEL_DIR), local_files_only=True)
model.eval()

label_map = {
    0: "Electricity",
    1: "Water",
    2: "Gas"
}

# Import models after db is initialized
from models import User

# -------------------------------
# In-Memory Database (complaints table can be migrated to SQLAlchemy later)
# -------------------------------
complaints_db = []

# -------------------------------
# AI Prediction Function
# -------------------------------
def predict_category_and_lang(text):
    """
    Uses fine-tuned transformer model
    """
    # Tokenize
    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        padding=True
    )

    # Predict
    with torch.no_grad():
        outputs = model(**inputs)
        probs = torch.softmax(outputs.logits, dim=1)
        confidence, pred = torch.max(probs, dim=1)

    category = label_map[pred.item()]

    # Simple language detection (can improve later)
    roman_urdu_indicators = ['hai', 'nahi', 'raha', 'bijli', 'pani', 'gas']
    lang = "Roman Urdu" if any(w in text.lower() for w in roman_urdu_indicators) else "English"

    return category, round(confidence.item() * 100, 2), lang


# -------------------------------
# Routes
# -------------------------------
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/complaint', methods=['GET', 'POST'])
@login_required
def complaint():
    if request.method == 'POST':
        name = request.form.get('name')
        contact = request.form.get('contact')
        details = request.form.get('details')

        # AI Analysis
        category, confidence, lang = predict_category_and_lang(details)

        new_complaint = {
            'id': len(complaints_db) + 1001,
            'name': name,
            'contact': contact,
            'details': details,
            'category': category,
            'confidence': f"{confidence}%",
            'language': lang,
            'submitted_by': getattr(current_user, 'full_name', current_user.username if current_user.is_authenticated else name),
            'status': 'In Progress',
            'date': datetime.now().strftime("%Y-%m-%d %H:%M")
        }

        complaints_db.insert(0, new_complaint)
        return redirect(url_for('dashboard'))

    return render_template('file_complaint.html')


@app.route('/status')
@login_required
def dashboard():
    total = len(complaints_db)
    resolved = sum(1 for c in complaints_db if c['status'] == 'Resolved')
    in_progress = total - resolved

    return render_template(
        'dashboard.html',
        complaints=complaints_db,
        total=total,
        resolved=resolved,
        in_progress=in_progress
    )


# -------------------------------
# Authentication routes
# -------------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    error = None
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        if not full_name or not username or not email or not password:
            error = 'Please fill all fields.'
        elif User.query.filter((User.email == email) | (User.username == username)).first():
            error = 'User with that email or username already exists.'
        else:
            user = User(full_name=full_name, username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for('dashboard'))

    return render_template('register.html', error=error)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    error = None
    if request.method == 'POST':
        identifier = request.form.get('identifier')
        password = request.form.get('password')
        user = None
        if '@' in (identifier or ''):
            user = User.query.filter_by(email=identifier).first()
        else:
            user = User.query.filter_by(username=identifier).first()

        if user is None or not user.check_password(password):
            error = 'Invalid credentials.'
        else:
            login_user(user)
            return redirect(url_for('dashboard'))

    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('home'))


if __name__ == '__main__':
    app.run(debug=True)
