import os
import secrets
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request, flash, send_file, jsonify
from flask_login import login_user, logout_user, login_required, current_user

from config import Config
from extensions import db, login_manager
from models import User, UserProfile, Proposal, CoverLetter, GigDescription, PricingHistory, ClientReply, Invoice, Contract
from ai import (
    generate_proposal,
    generate_cover_letter,
    generate_gig_description,
    generate_pricing_suggestions,
    generate_client_reply,
    generate_contract,
)
from pdf_utils import text_to_pdf

# load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager.init_app(app)

with app.app_context():
    db.create_all()


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------- AUTH ----------

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("Email already registered. Please log in.", "danger")
            return redirect(url_for("login"))

        user = User(name=name, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        profile = UserProfile(user_id=user.id, bio="", ai_credits=50)
        db.session.add(profile)
        db.session.commit()

        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("auth/register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")
        return redirect(url_for("login"))

    return render_template("auth/login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = secrets.token_urlsafe(24)
            user.reset_token = token
            db.session.commit()
            # In production this would be emailed. For this app we show the link directly.
            flash(f"Reset link generated: {url_for('reset_password', token=token, _external=True)}", "info")
        else:
            flash("If that email exists, a reset link has been generated.", "info")
        return redirect(url_for("forgot_password"))

    return render_template("auth/forgot_password.html")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = User.query.filter_by(reset_token=token).first()
    if not user:
        flash("Invalid or expired reset link.", "danger")
        return redirect(url_for("login"))

    if request.method == "POST":
        password = request.form.get("password", "")
        if not password:
            flash("Password is required.", "danger")
            return redirect(url_for("reset_password", token=token))

        user.set_password(password)
        user.reset_token = None
        db.session.commit()
        flash("Password updated. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("auth/reset_password.html", token=token)


# ---------- DASHBOARD ----------

@app.route("/dashboard")
@login_required
def dashboard():
    proposal_count = Proposal.query.filter_by(user_id=current_user.id).count()
    cover_letter_count = CoverLetter.query.filter_by(user_id=current_user.id).count()
    recent_proposals = Proposal.query.filter_by(user_id=current_user.id).order_by(Proposal.created_at.desc()).limit(5).all()
    recent_cover_letters = CoverLetter.query.filter_by(user_id=current_user.id).order_by(CoverLetter.created_at.desc()).limit(5).all()

    return render_template(
        "dashboard/index.html",
        proposal_count=proposal_count,
        cover_letter_count=cover_letter_count,
        recent_proposals=recent_proposals,
        recent_cover_letters=recent_cover_letters,
    )


# ---------- PROPOSALS ----------

@app.route("/proposals")
@login_required
def proposals_list():
    proposals = Proposal.query.filter_by(user_id=current_user.id).order_by(Proposal.created_at.desc()).all()
    return render_template("proposals/list.html", proposals=proposals)


@app.route("/proposals/generate", methods=["GET", "POST"])
@login_required
def proposals_generate():
    if request.method == "POST":
        client_name = request.form.get("client_name", "")
        project_title = request.form.get("project_title", "")
        project_description = request.form.get("project_description", "")
        skills = request.form.get("skills", "")
        budget = request.form.get("budget", "")
        timeline = request.form.get("timeline", "")
        tone = request.form.get("tone", "Professional")

        content, error = generate_proposal(client_name, project_title, project_description, skills, budget, timeline, tone)
        if error:
            flash(error, "warning")
            content = content or ""

        proposal = Proposal(
            user_id=current_user.id,
            client_name=client_name,
            project_title=project_title,
            project_description=project_description,
            skills=skills,
            budget=budget,
            timeline=timeline,
            tone=tone,
            content=content,
            status="draft",
        )
        db.session.add(proposal)
        db.session.commit()

        flash("Proposal generated.", "success")
        return redirect(url_for("proposals_view", proposal_id=proposal.id))

    return render_template("proposals/generate.html")


@app.route("/proposals/<int:proposal_id>")
@login_required
def proposals_view(proposal_id):
    proposal = Proposal.query.filter_by(id=proposal_id, user_id=current_user.id).first_or_404()
    return render_template("proposals/view.html", proposal=proposal)


@app.route("/proposals/<int:proposal_id>/edit", methods=["GET", "POST"])
@login_required
def proposals_edit(proposal_id):
    proposal = Proposal.query.filter_by(id=proposal_id, user_id=current_user.id).first_or_404()

    if request.method == "POST":
        proposal.client_name = request.form.get("client_name", proposal.client_name)
        proposal.project_title = request.form.get("project_title", proposal.project_title)
        proposal.content = request.form.get("content", proposal.content)
        proposal.status = request.form.get("status", proposal.status)
        db.session.commit()
        flash("Proposal updated.", "success")
        return redirect(url_for("proposals_view", proposal_id=proposal.id))

    return render_template("proposals/edit.html", proposal=proposal)


@app.route("/proposals/<int:proposal_id>/regenerate", methods=["POST"])
@login_required
def proposals_regenerate(proposal_id):
    proposal = Proposal.query.filter_by(id=proposal_id, user_id=current_user.id).first_or_404()
    content, error = generate_proposal(
        proposal.client_name, proposal.project_title, proposal.project_description,
        proposal.skills, proposal.budget, proposal.timeline, proposal.tone
    )
    if error:
        flash(error, "warning")
    else:
        proposal.content = content
        db.session.commit()
        flash("Proposal regenerated.", "success")
    return redirect(url_for("proposals_view", proposal_id=proposal.id))


@app.route("/proposals/<int:proposal_id>/copy", methods=["POST"])
@login_required
def proposals_copy(proposal_id):
    original = Proposal.query.filter_by(id=proposal_id, user_id=current_user.id).first_or_404()
    copy = Proposal(
        user_id=current_user.id,
        client_name=original.client_name,
        project_title=f"{original.project_title} (Copy)",
        project_description=original.project_description,
        skills=original.skills,
        budget=original.budget,
        timeline=original.timeline,
        tone=original.tone,
        content=original.content,
        status="draft",
    )
    db.session.add(copy)
    db.session.commit()
    flash("Proposal copied.", "success")
    return redirect(url_for("proposals_view", proposal_id=copy.id))


@app.route("/proposals/<int:proposal_id>/delete", methods=["POST"])
@login_required
def proposals_delete(proposal_id):
    proposal = Proposal.query.filter_by(id=proposal_id, user_id=current_user.id).first_or_404()
    db.session.delete(proposal)
    db.session.commit()
    flash("Proposal deleted.", "info")
    return redirect(url_for("proposals_list"))


@app.route("/proposals/<int:proposal_id>/export-pdf")
@login_required
def proposals_export_pdf(proposal_id):
    proposal = Proposal.query.filter_by(id=proposal_id, user_id=current_user.id).first_or_404()
    pdf_buffer = text_to_pdf(proposal.project_title or "Proposal", proposal.content or "")
    return send_file(pdf_buffer, as_attachment=True, download_name=f"proposal_{proposal.id}.pdf", mimetype="application/pdf")


# ---------- COVER LETTERS ----------

@app.route("/cover-letters")
@login_required
def cover_letters_list():
    letters = CoverLetter.query.filter_by(user_id=current_user.id).order_by(CoverLetter.created_at.desc()).all()
    return render_template("cover_letters/list.html", letters=letters)


@app.route("/cover-letters/generate", methods=["GET", "POST"])
@login_required
def cover_letters_generate():
    if request.method == "POST":
        job_title = request.form.get("job_title", "")
        company_name = request.form.get("company_name", "")
        experience = request.form.get("experience", "")
        skills = request.form.get("skills", "")
        portfolio_url = request.form.get("portfolio_url", "")

        content, error = generate_cover_letter(job_title, company_name, experience, skills, portfolio_url)
        if error:
            flash(error, "warning")
            content = content or ""

        letter = CoverLetter(
            user_id=current_user.id,
            job_title=job_title,
            company_name=company_name,
            experience=experience,
            skills=skills,
            portfolio_url=portfolio_url,
            content=content,
        )
        db.session.add(letter)
        db.session.commit()

        flash("Cover letter generated.", "success")
        return redirect(url_for("cover_letters_view", letter_id=letter.id))

    return render_template("cover_letters/generate.html")


@app.route("/cover-letters/<int:letter_id>")
@login_required
def cover_letters_view(letter_id):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    return render_template("cover_letters/view.html", letter=letter)


@app.route("/cover-letters/<int:letter_id>/regenerate", methods=["POST"])
@login_required
def cover_letters_regenerate(letter_id):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    content, error = generate_cover_letter(letter.job_title, letter.company_name, letter.experience, letter.skills, letter.portfolio_url)
    if error:
        flash(error, "warning")
    else:
        letter.content = content
        db.session.commit()
        flash("Cover letter regenerated.", "success")
    return redirect(url_for("cover_letters_view", letter_id=letter.id))


@app.route("/cover-letters/<int:letter_id>/delete", methods=["POST"])
@login_required
def cover_letters_delete(letter_id):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    db.session.delete(letter)
    db.session.commit()
    flash("Cover letter deleted.", "info")
    return redirect(url_for("cover_letters_list"))


@app.route("/cover-letters/<int:letter_id>/export-pdf")
@login_required
def cover_letters_export_pdf(letter_id):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    pdf_buffer = text_to_pdf(f"{letter.job_title} - {letter.company_name}", letter.content or "")
    return send_file(pdf_buffer, as_attachment=True, download_name=f"cover_letter_{letter.id}.pdf", mimetype="application/pdf")


# ---------- GIG DESCRIPTIONS (Day 3) ----------

@app.route("/gigs")
@login_required
def gigs_list():
    gigs = GigDescription.query.filter_by(user_id=current_user.id).order_by(GigDescription.created_at.desc()).all()
    return render_template("gigs/list.html", gigs=gigs)


@app.route("/gigs/generate", methods=["GET", "POST"])
@login_required
def gigs_generate():
    if request.method == "POST":
        service_category = request.form.get("service_category", "")
        skills = request.form.get("skills", "")
        experience_level = request.form.get("experience_level", "")
        delivery_time = request.form.get("delivery_time", "")
        features = request.form.get("features", "")
        revisions = request.form.get("revisions", "")

        description, seo_keywords, faq_suggestions, error = generate_gig_description(
            service_category, skills, experience_level, delivery_time, features, revisions
        )
        if error:
            flash(error, "warning")

        gig = GigDescription(
            user_id=current_user.id,
            service_category=service_category,
            skills=skills,
            experience_level=experience_level,
            delivery_time=delivery_time,
            features=features,
            revisions=revisions,
            description=description or "",
            seo_keywords=seo_keywords or "",
            faq_suggestions=faq_suggestions or "",
        )
        db.session.add(gig)
        db.session.commit()
        flash("Gig description generated!", "success")
        return redirect(url_for("gigs_view", gig_id=gig.id))

    return render_template("gigs/generate.html")


@app.route("/gigs/<int:gig_id>")
@login_required
def gigs_view(gig_id):
    gig = GigDescription.query.filter_by(id=gig_id, user_id=current_user.id).first_or_404()
    return render_template("gigs/view.html", gig=gig)


@app.route("/gigs/<int:gig_id>/delete", methods=["POST"])
@login_required
def gigs_delete(gig_id):
    gig = GigDescription.query.filter_by(id=gig_id, user_id=current_user.id).first_or_404()
    db.session.delete(gig)
    db.session.commit()
    flash("Gig deleted.", "info")
    return redirect(url_for("gigs_list"))


# ---------- PRICING CALCULATOR (Day 3) ----------

@app.route("/pricing")
@login_required
def pricing_list():
    history = PricingHistory.query.filter_by(user_id=current_user.id).order_by(PricingHistory.created_at.desc()).all()
    return render_template("pricing/list.html", history=history)


@app.route("/pricing/calculate", methods=["GET", "POST"])
@login_required
def pricing_calculate():
    if request.method == "POST":
        hourly_rate = float(request.form.get("hourly_rate", 0) or 0)
        estimated_hours = float(request.form.get("estimated_hours", 0) or 0)
        complexity = request.form.get("project_complexity", "Medium")
        urgency = request.form.get("urgency", "Normal")
        additional = float(request.form.get("additional_charges", 0) or 0)
        tax = float(request.form.get("tax", 0) or 0)

        # complexity multipliers
        complexity_mult = {"Low": 1.0, "Medium": 1.3, "High": 1.6, "Very High": 2.0}.get(complexity, 1.3)
        urgency_mult = {"Normal": 1.0, "Urgent": 1.25, "Rush": 1.5}.get(urgency, 1.0)

        base_price = round(hourly_rate * estimated_hours * complexity_mult * urgency_mult, 2)
        taxed = round(base_price * (tax / 100), 2)
        final_price = round(base_price + additional + taxed, 2)

        ai_data, error = generate_pricing_suggestions(hourly_rate, estimated_hours, complexity, urgency, additional, tax, base_price, final_price)
        if error:
            flash(error, "warning")
            ai_data = {}

        record = PricingHistory(
            user_id=current_user.id,
            hourly_rate=hourly_rate,
            estimated_hours=estimated_hours,
            project_complexity=complexity,
            urgency=urgency,
            additional_charges=additional,
            tax=tax,
            base_price=base_price,
            final_price=final_price,
            suggested_price=ai_data.get("suggested_price", final_price),
            ai_delivery_time=ai_data.get("delivery_time", ""),
            market_analysis=ai_data.get("market_analysis", ""),
            improvement_tips=ai_data.get("improvement_tips", ""),
        )
        db.session.add(record)
        db.session.commit()
        flash("Pricing calculated!", "success")
        return redirect(url_for("pricing_view", record_id=record.id))

    return render_template("pricing/calculate.html")


@app.route("/pricing/<int:record_id>")
@login_required
def pricing_view(record_id):
    record = PricingHistory.query.filter_by(id=record_id, user_id=current_user.id).first_or_404()
    return render_template("pricing/view.html", record=record)


@app.route("/pricing/<int:record_id>/delete", methods=["POST"])
@login_required
def pricing_delete(record_id):
    record = PricingHistory.query.filter_by(id=record_id, user_id=current_user.id).first_or_404()
    db.session.delete(record)
    db.session.commit()
    flash("Record deleted.", "info")
    return redirect(url_for("pricing_list"))


# ---------- CLIENT REPLY GENERATOR (Day 5) ----------

@app.route("/replies")
@login_required
def replies_list():
    replies = ClientReply.query.filter_by(user_id=current_user.id).order_by(ClientReply.created_at.desc()).all()
    return render_template("replies/list.html", replies=replies)


@app.route("/replies/generate", methods=["GET", "POST"])
@login_required
def replies_generate():
    if request.method == "POST":
        client_message = request.form.get("client_message", "")
        tone = request.form.get("tone", "Professional")

        reply_content, error = generate_client_reply(client_message, tone)
        if error:
            flash(error, "warning")
            reply_content = reply_content or ""

        record = ClientReply(
            user_id=current_user.id,
            client_message=client_message,
            tone=tone,
            reply_content=reply_content,
        )
        db.session.add(record)
        db.session.commit()
        flash("Reply generated!", "success")
        return redirect(url_for("replies_view", reply_id=record.id))

    return render_template("replies/generate.html")


@app.route("/replies/<int:reply_id>")
@login_required
def replies_view(reply_id):
    reply = ClientReply.query.filter_by(id=reply_id, user_id=current_user.id).first_or_404()
    return render_template("replies/view.html", reply=reply)


@app.route("/replies/<int:reply_id>/regenerate", methods=["POST"])
@login_required
def replies_regenerate(reply_id):
    reply = ClientReply.query.filter_by(id=reply_id, user_id=current_user.id).first_or_404()
    reply_content, error = generate_client_reply(reply.client_message, reply.tone)
    if error:
        flash(error, "warning")
    else:
        reply.reply_content = reply_content
        db.session.commit()
        flash("Reply regenerated!", "success")
    return redirect(url_for("replies_view", reply_id=reply.id))


@app.route("/replies/<int:reply_id>/delete", methods=["POST"])
@login_required
def replies_delete(reply_id):
    reply = ClientReply.query.filter_by(id=reply_id, user_id=current_user.id).first_or_404()
    db.session.delete(reply)
    db.session.commit()
    flash("Reply deleted.", "info")
    return redirect(url_for("replies_list"))


@app.route("/replies/<int:reply_id>/export-pdf")
@login_required
def replies_export_pdf(reply_id):
    reply = ClientReply.query.filter_by(id=reply_id, user_id=current_user.id).first_or_404()
    pdf_buffer = text_to_pdf(f"Client Reply - {reply.tone}", reply.reply_content or "")
    return send_file(pdf_buffer, as_attachment=True, download_name=f"client_reply_{reply.id}.pdf", mimetype="application/pdf")


# ---------- INVOICE GENERATOR (Day 5) ----------

@app.route("/invoices")
@login_required
def invoices_list():
    invoices = Invoice.query.filter_by(user_id=current_user.id).order_by(Invoice.created_at.desc()).all()
    return render_template("invoices/list.html", invoices=invoices)


@app.route("/invoices/create", methods=["GET", "POST"])
@login_required
def invoices_create():
    if request.method == "POST":
        invoice_number = request.form.get("invoice_number", "")
        client_name = request.form.get("client_name", "")
        project_details = request.form.get("project_details", "")
        services = request.form.get("services", "")
        amount = float(request.form.get("amount", 0) or 0)
        due_date = request.form.get("due_date", "")
        tax = float(request.form.get("tax", 0) or 0)
        total_amount = round(amount + (amount * tax / 100), 2)

        invoice = Invoice(
            user_id=current_user.id,
            invoice_number=invoice_number,
            client_name=client_name,
            project_details=project_details,
            services=services,
            amount=amount,
            due_date=due_date,
            tax=tax,
            total_amount=total_amount,
        )
        db.session.add(invoice)
        db.session.commit()
        flash("Invoice created!", "success")
        return redirect(url_for("invoices_view", invoice_id=invoice.id))

    return render_template("invoices/create.html")


@app.route("/invoices/<int:invoice_id>")
@login_required
def invoices_view(invoice_id):
    invoice = Invoice.query.filter_by(id=invoice_id, user_id=current_user.id).first_or_404()
    return render_template("invoices/view.html", invoice=invoice)


@app.route("/invoices/<int:invoice_id>/delete", methods=["POST"])
@login_required
def invoices_delete(invoice_id):
    invoice = Invoice.query.filter_by(id=invoice_id, user_id=current_user.id).first_or_404()
    db.session.delete(invoice)
    db.session.commit()
    flash("Invoice deleted.", "info")
    return redirect(url_for("invoices_list"))


@app.route("/invoices/<int:invoice_id>/export-pdf")
@login_required
def invoices_export_pdf(invoice_id):
    invoice = Invoice.query.filter_by(id=invoice_id, user_id=current_user.id).first_or_404()
    body = f"""Invoice Number: {invoice.invoice_number}
Client: {invoice.client_name}
Project Details: {invoice.project_details}
Services: {invoice.services}
Amount: ${invoice.amount}
Tax: {invoice.tax}%
Total Amount: ${invoice.total_amount}
Due Date: {invoice.due_date}
"""
    pdf_buffer = text_to_pdf(f"Invoice - {invoice.invoice_number}", body)
    return send_file(pdf_buffer, as_attachment=True, download_name=f"invoice_{invoice.id}.pdf", mimetype="application/pdf")


# ---------- CONTRACT GENERATOR (Day 5) ----------

@app.route("/contracts")
@login_required
def contracts_list():
    contracts = Contract.query.filter_by(user_id=current_user.id).order_by(Contract.created_at.desc()).all()
    return render_template("contracts/list.html", contracts=contracts)


@app.route("/contracts/generate", methods=["GET", "POST"])
@login_required
def contracts_generate():
    if request.method == "POST":
        client_name = request.form.get("client_name", "")
        freelancer_name = request.form.get("freelancer_name", "")
        project_scope = request.form.get("project_scope", "")
        timeline = request.form.get("timeline", "")
        payment_terms = request.form.get("payment_terms", "")
        terms_conditions = request.form.get("terms_conditions", "")

        content, error = generate_contract(client_name, freelancer_name, project_scope, timeline, payment_terms, terms_conditions)
        if error:
            flash(error, "warning")
            content = content or ""

        contract = Contract(
            user_id=current_user.id,
            client_name=client_name,
            freelancer_name=freelancer_name,
            project_scope=project_scope,
            timeline=timeline,
            payment_terms=payment_terms,
            terms_conditions=terms_conditions,
            content=content,
        )
        db.session.add(contract)
        db.session.commit()
        flash("Contract generated!", "success")
        return redirect(url_for("contracts_view", contract_id=contract.id))

    return render_template("contracts/generate.html")


@app.route("/contracts/<int:contract_id>")
@login_required
def contracts_view(contract_id):
    contract = Contract.query.filter_by(id=contract_id, user_id=current_user.id).first_or_404()
    return render_template("contracts/view.html", contract=contract)


@app.route("/contracts/<int:contract_id>/delete", methods=["POST"])
@login_required
def contracts_delete(contract_id):
    contract = Contract.query.filter_by(id=contract_id, user_id=current_user.id).first_or_404()
    db.session.delete(contract)
    db.session.commit()
    flash("Contract deleted.", "info")
    return redirect(url_for("contracts_list"))


@app.route("/contracts/<int:contract_id>/export-pdf")
@login_required
def contracts_export_pdf(contract_id):
    contract = Contract.query.filter_by(id=contract_id, user_id=current_user.id).first_or_404()
    pdf_buffer = text_to_pdf(f"Contract - {contract.client_name}", contract.content or "")
    return send_file(pdf_buffer, as_attachment=True, download_name=f"contract_{contract.id}.pdf", mimetype="application/pdf")


# ---------- ENTRY POINT (must be last so every route above is registered) ----------

if __name__ == "__main__":
    app.run(debug=True)