from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    reset_token = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    profile = db.relationship("UserProfile", backref="user", uselist=False, cascade="all, delete-orphan")
    proposals = db.relationship("Proposal", backref="user", cascade="all, delete-orphan")
    cover_letters = db.relationship("CoverLetter", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class UserProfile(db.Model):
    __tablename__ = "user_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    bio = db.Column(db.Text)
    ai_credits = db.Column(db.Integer, default=50)


class Proposal(db.Model):
    __tablename__ = "proposals"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    client_name = db.Column(db.String(150))
    project_title = db.Column(db.String(200), nullable=False)
    project_description = db.Column(db.Text)
    skills = db.Column(db.String(300))
    budget = db.Column(db.String(50))
    timeline = db.Column(db.String(50))
    tone = db.Column(db.String(30))
    content = db.Column(db.Text)
    status = db.Column(db.String(20), default="draft")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CoverLetter(db.Model):
    __tablename__ = "cover_letters"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    job_title = db.Column(db.String(150))
    company_name = db.Column(db.String(150))
    experience = db.Column(db.Text)
    skills = db.Column(db.String(300))
    portfolio_url = db.Column(db.String(300))
    content = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class GigDescription(db.Model):
    __tablename__ = "gig_descriptions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    service_category = db.Column(db.String(150))
    skills = db.Column(db.String(300))
    experience_level = db.Column(db.String(50))
    delivery_time = db.Column(db.String(50))
    features = db.Column(db.Text)
    revisions = db.Column(db.String(50))
    description = db.Column(db.Text)
    seo_keywords = db.Column(db.Text)
    faq_suggestions = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PricingHistory(db.Model):
    __tablename__ = "pricing_history"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    hourly_rate = db.Column(db.Float)
    estimated_hours = db.Column(db.Float)
    project_complexity = db.Column(db.String(50))
    urgency = db.Column(db.String(50))
    additional_charges = db.Column(db.Float, default=0)
    tax = db.Column(db.Float, default=0)
    base_price = db.Column(db.Float)
    final_price = db.Column(db.Float)
    suggested_price = db.Column(db.Float)
    ai_delivery_time = db.Column(db.String(100))
    market_analysis = db.Column(db.Text)
    improvement_tips = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
class ClientReply(db.Model):
    __tablename__ = "client_replies"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    client_message = db.Column(db.Text)
    tone = db.Column(db.String(50))
    reply_content = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Invoice(db.Model):
    __tablename__ = "invoices"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    invoice_number = db.Column(db.String(50))
    client_name = db.Column(db.String(150))
    project_details = db.Column(db.Text)
    services = db.Column(db.Text)
    amount = db.Column(db.Float)
    due_date = db.Column(db.String(50))
    tax = db.Column(db.Float, default=0)
    total_amount = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Contract(db.Model):
    __tablename__ = "contracts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    client_name = db.Column(db.String(150))
    freelancer_name = db.Column(db.String(150))
    project_scope = db.Column(db.Text)
    timeline = db.Column(db.String(100))
    payment_terms = db.Column(db.Text)
    terms_conditions = db.Column(db.Text)
    content = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)