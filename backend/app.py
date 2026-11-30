
import os
import re
import time
import logging
import secrets
import hashlib
import hmac
import smtplib
import threading

from datetime import datetime, timezone
from email.message import EmailMessage
from functools import wraps
from pathlib import Path

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from dotenv import load_dotenv
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError


# =====================================================
# APPLICATION CONFIGURATION
# =====================================================

load_dotenv(Path(__file__).resolve().parent / ".env")

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "sqlite:///portfolio.db"
).replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True,
    "pool_recycle": 180,
    "pool_size": 3,
    "max_overflow": 2,
    "pool_timeout": 15
} if app.config["SQLALCHEMY_DATABASE_URI"].startswith(
    "postgresql"
) else {}

app.config["MAX_CONTENT_LENGTH"] = 9 * 1024 * 1024


# =====================================================
# CORS CONFIGURATION
# =====================================================

origins = [
    x.strip()
    for x in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173"
    ).split(",")
    if x.strip()
]

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": origins
        }
    }
)

db = SQLAlchemy(app)

logging.basicConfig(level=logging.INFO)


# =====================================================
# DATABASE MODELS
# =====================================================

class Message(db.Model):

    __tablename__ = "message"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(120),
        nullable=False
    )

    email = db.Column(
        db.String(255),
        nullable=False
    )

    company = db.Column(db.String(150))

    subject = db.Column(
        db.String(200),
        nullable=False
    )

    message = db.Column(
        db.Text,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="new",
        nullable=False
    )

    def json(self):

        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "company": self.company,
            "subject": self.subject,
            "message": self.message,
            "created_at": self.created_at.isoformat(),
            "status": self.status
        }


class LoginToken(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    token_hash = db.Column(
        db.String(64),
        unique=True,
        nullable=False
    )

    expires_at = db.Column(
        db.Integer,
        nullable=False
    )


# =====================================================
# RATE LIMITING
# =====================================================

# In-memory rate limiting.
# For multi-worker production use Redis or edge rate limits.

rate = {}

rate_lock = threading.Lock()


def limited(key, limit, window):

    now = time.time()

    with rate_lock:

        old = [
            t for t in rate.get(key, [])
            if now - t < window
        ]

        if len(old) >= limit:
            return True

        old.append(now)

        rate[key] = old

        if len(rate) > 5000:

            for k in list(rate)[:1000]:

                if all(
                    now - t > window
                    for t in rate[k]
                ):
                    rate.pop(k, None)

        return False


# =====================================================
# EMAIL SERVICE
# =====================================================

def send_email(
    recipient,
    subject,
    body,
    reply_to=None
):

    user = os.getenv("SMTP_USER")

    pwd = os.getenv("SMTP_PASSWORD")

    if not user or not pwd:

        app.logger.warning(
            "SMTP not configured; notification skipped"
        )

        return False

    msg = EmailMessage()

    msg["From"] = os.getenv(
        "FROM_EMAIL",
        user
    )

    msg["To"] = recipient

    msg["Subject"] = subject

    if reply_to:
        msg["Reply-To"] = reply_to

    msg.set_content(body)

    with smtplib.SMTP(
        os.getenv("SMTP_HOST", "smtp.gmail.com"),
        int(os.getenv("SMTP_PORT", "587")),
        timeout=12
    ) as smtp:

        smtp.starttls()

        smtp.login(user, pwd)

        smtp.send_message(msg)

    return True


# =====================================================
# ROOT API - NEW
# =====================================================

@app.get("/")
def home():

    return jsonify({
        "message": "Portfolio Backend API",
        "status": "running",
        "health_endpoint": "/api/health"
    }), 200


# =====================================================
# HEALTH CHECK API - UPDATED
# =====================================================

@app.get("/api/health")
def health():

    try:

        db.session.execute(
            text("SELECT 1")
        )

        return jsonify({
            "status": "ok",
            "database": "connected",
            "database_type": db.engine.dialect.name
        }), 200

    except SQLAlchemyError:

        db.session.rollback()

        app.logger.exception(
            "Database connection failed"
        )

        return jsonify({
            "status": "error",
            "database": "disconnected"
        }), 503


# =====================================================
# CONTACT FORM API
# =====================================================

@app.post("/api/contact")
def contact():

    if limited(
        "contact:" + request.remote_addr,
        5,
        3600
    ):

        return jsonify(
            error="Too many messages. Please try again later."
        ), 429

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify(
            error="Invalid JSON"
        ), 400

    if data.get("website"):

        return jsonify(
            success=True,
            message="Received"
        ), 200

    vals = {
        k: str(data.get(k, "")).strip()
        for k in [
            "name",
            "email",
            "company",
            "subject",
            "message"
        ]
    }

    if (
        not 2 <= len(vals["name"]) <= 120

        or not re.fullmatch(
            r"[^\s@]+@[^\s@]+\.[^\s@]+",
            vals["email"]
        )

        or len(vals["email"]) > 255

        or not 3 <= len(vals["subject"]) <= 200

        or not 10 <= len(vals["message"]) <= 5000

        or len(vals["company"]) > 150
    ):

        return jsonify(
            error="Please enter a valid name, email, subject and message."
        ), 400

    try:

        m = Message(**vals)

        db.session.add(m)

        db.session.commit()

    except SQLAlchemyError:

        db.session.rollback()

        app.logger.exception(
            "Contact database save failed"
        )

        return jsonify(
            error="Unable to save your message. Please try again."
        ), 503

    owner = os.getenv(
        "OWNER_EMAIL",
        os.getenv("SMTP_USER", "")
    )

    try:

        if owner:

            send_email(
                owner,
                "Portfolio enquiry: " + vals["subject"],
                (
                    f"From: {vals['name']}\n"
                    f"Email: {vals['email']}\n"
                    f"Company: {vals['company']}\n\n"
                    f"{vals['message']}"
                ),
                reply_to=vals["email"]
            )

        if os.getenv(
            "SEND_AUTOREPLY",
            "true"
        ).lower() == "true":

            send_email(
                vals["email"],
                "Thanks for contacting Vamsi Krishna",
                (
                    f"Hi {vals['name']},\n\n"
                    "Thank you for reaching out. "
                    "I received your message and will "
                    "reply as soon as I can.\n\n"
                    "Regards,\n"
                    "Vamsi Krishna"
                )
            )

    except Exception:

        app.logger.exception(
            "Email failed; message was still saved"
        )

    return jsonify(
        success=True,
        message="Your message was saved."
    ), 201


# =====================================================
# ADMIN LOGIN API
# =====================================================

@app.post("/api/admin/login")
def admin_login():

    if limited(
        "login:" + request.remote_addr,
        8,
        900
    ):

        return jsonify(
            error="Too many login attempts"
        ), 429

    password = os.getenv(
        "ADMIN_PASSWORD",
        ""
    ).strip()

    if (
        len(password) < 12
        or password.startswith("REPLACE_")
    ):

        return jsonify(
            error=(
                "Owner password is not configured. "
                "Run python setup_admin.py in backend, "
                "then restart Flask."
            )
        ), 503

    data = request.get_json(silent=True) or {}

    if (
        not isinstance(data, dict)

        or not hmac.compare_digest(
            str(
                data.get("password", "")
            ).encode("utf-8"),

            password.encode("utf-8")
        )
    ):

        return jsonify(
            error="Invalid credentials"
        ), 401

    token = secrets.token_urlsafe(40)

    try:

        db.session.add(
            LoginToken(
                token_hash=hashlib.sha256(
                    token.encode()
                ).hexdigest(),

                expires_at=int(time.time()) + 3600
            )
        )

        db.session.commit()

    except SQLAlchemyError:

        db.session.rollback()

        app.logger.exception(
            "Login database error"
        )

        return jsonify(
            error="Database unavailable. Check connection and run init-db."
        ), 503

    return jsonify(
        token=token,
        expires_in=3600
    )


# =====================================================
# AUTHENTICATION DECORATOR
# =====================================================

def auth(f):

    @wraps(f)
    def wrapper(*a, **kw):

        header = request.headers.get(
            "Authorization",
            ""
        )

        if not header.startswith("Bearer "):

            return jsonify(
                error="Unauthorized"
            ), 401

        token = header[7:]

        record = LoginToken.query.filter_by(
            token_hash=hashlib.sha256(
                token.encode()
            ).hexdigest()
        ).first()

        if (
            not record
            or record.expires_at < int(time.time())
        ):

            return jsonify(
                error="Invalid or expired session"
            ), 401

        return f(*a, **kw)

    return wrapper


# =====================================================
# ADMIN LOGOUT API
# =====================================================

@app.post("/api/admin/logout")
@auth
def logout():

    token = request.headers["Authorization"][7:]

    LoginToken.query.filter_by(
        token_hash=hashlib.sha256(
            token.encode()
        ).hexdigest()
    ).delete()

    db.session.commit()

    return jsonify(
        success=True
    )


# =====================================================
# ADMIN INBOX API
# =====================================================

@app.get("/api/admin/messages")
@auth
def messages():

    return jsonify([
        m.json()

        for m in Message.query.order_by(
            Message.created_at.desc()
        ).limit(500).all()
    ])


# =====================================================
# UPDATE MESSAGE STATUS API
# =====================================================

@app.patch("/api/admin/messages/<int:message_id>")
@auth
def update_message(message_id):

    m = db.session.get(
        Message,
        message_id
    )

    if not m:

        return jsonify(
            error="Not found"
        ), 404

    status = (
        request.get_json(silent=True) or {}
    ).get("status")

    if status not in (
        "new",
        "read",
        "replied"
    ):

        return jsonify(
            error="Invalid status"
        ), 400

    m.status = status

    db.session.commit()

    return jsonify(
        m.json()
    )


# =====================================================
# DELETE MESSAGE API
# =====================================================

@app.delete("/api/admin/messages/<int:message_id>")
@auth
def delete_message(message_id):

    m = db.session.get(
        Message,
        message_id
    )

    if not m:

        return jsonify(
            error="Not found"
        ), 404

    try:

        db.session.delete(m)

        db.session.commit()

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify(
            error="Unable to delete message"
        ), 503

    return jsonify(
        success=True
    )


# =====================================================
# REGISTER CMS MODULE
# =====================================================

from cms import register

register(app, db, auth)


# =====================================================
# DATABASE INITIALIZATION COMMAND
# =====================================================

@app.cli.command("init-db")
def init_db():

    db.create_all()

    print("Database tables created.")


# =====================================================
# LOCAL APPLICATION STARTUP
# =====================================================

if __name__ == "__main__":

    with app.app_context():

        db.create_all()

    app.run(
        host="127.0.0.1",

        port=int(
            os.getenv("PORT", "5000")
        ),

        debug=os.getenv(
            "FLASK_DEBUG",
            "false"
        ).lower() == "true"
    )
