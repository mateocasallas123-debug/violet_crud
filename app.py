import os
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, or_

# ------------------------------
# Basic Flask + SQLite setup
# ------------------------------
app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///violet.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = "dev-secret-key"  # for flash messages
db = SQLAlchemy(app)

# ------------------------------
# Models
# ------------------------------
class Doll(db.Model):
    __tablename__ = "dolls"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    letters = db.relationship("Letter", backref="doll", lazy=True)

    @property
    def in_process_count(self):
        return Letter.query.filter(
            Letter.doll_id == self.id,
            Letter.status.in_(["borrador", "revisado"])
        ).count()

class Client(db.Model):
    __tablename__ = "clients"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    city = db.Column(db.String(120), nullable=False)
    reason = db.Column(db.String(255), nullable=False)  # motivo
    contact = db.Column(db.String(120), nullable=False)
    letters = db.relationship("Letter", backref="client", lazy=True)

class Letter(db.Model):
    __tablename__ = "letters"
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=False)
    doll_id = db.Column(db.Integer, db.ForeignKey("dolls.id"), nullable=True)
    created_on = db.Column(db.Date, default=date.today, nullable=False)
    status = db.Column(db.String(20), default="borrador", nullable=False)  # borrador -> revisado -> enviado
    content = db.Column(db.Text, nullable=False)

# ------------------------------
# Helpers (Business Logic)
# ------------------------------
def suggest_auto_doll():
    """Return an active Doll with <5 letters in process, preferring the one with the fewest in-process."""
    dolls = Doll.query.filter_by(active=True).all()
    eligible = [(d, d.in_process_count) for d in dolls if d.in_process_count < 5]
    if not eligible:
        return None
    eligible.sort(key=lambda t: t[1])  # pick the doll with fewest in-process
    return eligible[0][0]

def can_advance(status):
    return status in ["borrador", "revisado"]

def next_status(status):
    flow = {"borrador": "revisado", "revisado": "enviado"}
    return flow.get(status, status)

# ------------------------------
# CLI: init/seed for quick demo
# ------------------------------
@app.cli.command("initdb")
def initdb():
    """Create tables."""
    db.create_all()
    print("DB initialized.")

@app.cli.command("seed")
def seed():
    """Seed some quick data for demo/testing."""
    if Doll.query.count() == 0:
        d1 = Doll(name="Violet Evergarden", age=14, active=True)
        d2 = Doll(name="Cattleya Baudelaire", age=20, active=True)
        d3 = Doll(name="Iris Cannary", age=18, active=True)
        db.session.add_all([d1, d2, d3])
    if Client.query.count() == 0:
        c1 = Client(name="Anne Magnolia", city="Leiden", reason="Carta para cumpleaños", contact="anne@example.com")
        c2 = Client(name="Oscar Webster", city="Leiden", reason="Obra de teatro", contact="oscar@example.com")
        c3 = Client(name="Aidan", city="Frontera", reason="Despedida", contact="aidan@example.com")
        db.session.add_all([c1, c2, c3])
    db.session.commit()
    if Letter.query.count() == 0:
        l1 = Letter(client_id=1, doll_id=1, status="borrador", content="Borrador de carta para Anne.")
        l2 = Letter(client_id=2, doll_id=2, status="revisado", content="Carta para Oscar, versión revisada.")
        l3 = Letter(client_id=3, doll_id=1, status="enviado", content="Carta enviada a la frontera.")
        db.session.add_all([l1, l2, l3])
        db.session.commit()
    print("Seed done.")

# ------------------------------
# Routes: Home & Report
# ------------------------------
@app.route("/")
def index():
    dolls_count = Doll.query.count()
    clients_count = Client.query.count()
    letters_count = Letter.query.count()
    # Simple KPIs
    sent = Letter.query.filter_by(status="enviado").count()
    in_process = Letter.query.filter(Letter.status.in_(["borrador", "revisado"])).count()
    return render_template("index.html",
                           dolls_count=dolls_count,
                           clients_count=clients_count,
                           letters_count=letters_count,
                           sent=sent, in_process=in_process)

@app.route("/report")
def report():
    # For each doll: total letters and distinct clients
    rows = db.session.query(
        Doll.id, Doll.name,
        func.count(Letter.id),
        func.count(func.distinct(Letter.client_id))
    ).outerjoin(Letter, Letter.doll_id == Doll.id).group_by(Doll.id).all()
    return render_template("report.html", rows=rows)

# ------------------------------
# Routes: Dolls CRUD
# ------------------------------
@app.route("/dolls")
def dolls_list():
    dolls = Doll.query.order_by(Doll.name.asc()).all()
    return render_template("dolls_list.html", dolls=dolls)

@app.route("/dolls/new", methods=["GET", "POST"])
def dolls_new():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        age = request.form.get("age", "").strip()
        active = True if request.form.get("active") == "on" else False
        if not name or not age:
            flash("Todos los campos son obligatorios.", "danger")
            return render_template("doll_form.html", doll=None)
        try:
            age = int(age)
        except ValueError:
            flash("La edad debe ser un número.", "danger")
            return render_template("doll_form.html", doll=None)
        d = Doll(name=name, age=age, active=active)
        db.session.add(d)
        db.session.commit()
        flash("Doll creada.", "success")
        return redirect(url_for("dolls_list"))
    return render_template("doll_form.html", doll=None)

@app.route("/dolls/<int:id>/edit", methods=["GET", "POST"])
def dolls_edit(id):
    doll = Doll.query.get_or_404(id)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        age = request.form.get("age", "").strip()
        active = True if request.form.get("active") == "on" else False
        if not name or not age:
            flash("Todos los campos son obligatorios.", "danger")
            return render_template("doll_form.html", doll=doll)
        try:
            age = int(age)
        except ValueError:
            flash("La edad debe ser un número.", "danger")
            return render_template("doll_form.html", doll=doll)
        doll.name = name
        doll.age = age
        doll.active = active
        db.session.commit()
        flash("Doll actualizada.", "success")
        return redirect(url_for("dolls_list"))
    return render_template("doll_form.html", doll=doll)

@app.route("/dolls/<int:id>/delete", methods=["POST"])
def dolls_delete(id):
    doll = Doll.query.get_or_404(id)
    if doll.letters:
        flash("No puedes eliminar una Doll que tiene cartas asociadas.", "danger")
        return redirect(url_for("dolls_list"))
    db.session.delete(doll)
    db.session.commit()
    flash("Doll eliminada.", "success")
    return redirect(url_for("dolls_list"))

# ------------------------------
# Routes: Clients CRUD + Search
# ------------------------------
@app.route("/clients")
def clients_list():
    q = request.args.get("q", "").strip()
    query = Client.query
    if q:
        query = query.filter(or_(Client.name.ilike(f"%{q}%"), Client.city.ilike(f"%{q}%")))
    clients = query.order_by(Client.name.asc()).all()
    return render_template("clients_list.html", clients=clients, q=q)

@app.route("/clients/new", methods=["GET", "POST"])
def clients_new():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        city = request.form.get("city", "").strip()
        reason = request.form.get("reason", "").strip()
        contact = request.form.get("contact", "").strip()
        if not all([name, city, reason, contact]):
            flash("Todos los campos son obligatorios.", "danger")
            return render_template("client_form.html", client=None)
        c = Client(name=name, city=city, reason=reason, contact=contact)
        db.session.add(c)
        db.session.commit()
        flash("Cliente creado.", "success")
        return redirect(url_for("clients_list"))
    return render_template("client_form.html", client=None)

@app.route("/clients/<int:id>/edit", methods=["GET", "POST"])
def clients_edit(id):
    client = Client.query.get_or_404(id)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        city = request.form.get("city", "").strip()
        reason = request.form.get("reason", "").strip()
        contact = request.form.get("contact", "").strip()
        if not all([name, city, reason, contact]):
            flash("Todos los campos son obligatorios.", "danger")
            return render_template("client_form.html", client=client)
        client.name = name
        client.city = city
        client.reason = reason
        client.contact = contact
        db.session.commit()
        flash("Cliente actualizado.", "success")
        return redirect(url_for("clients_list"))
    return render_template("client_form.html", client=client)

@app.route("/clients/<int:id>/delete", methods=["POST"])
def clients_delete(id):
    client = Client.query.get_or_404(id)
    if client.letters:
        flash("No puedes eliminar un cliente que tiene cartas asociadas.", "danger")
        return redirect(url_for("clients_list"))
    db.session.delete(client)
    db.session.commit()
    flash("Cliente eliminado.", "success")
    return redirect(url_for("clients_list"))

# ------------------------------
# Routes: Letters CRUD + Business Rules + Search
# ------------------------------
@app.route("/letters")
def letters_list():
    q = request.args.get("q", "").strip()
    query = Letter.query.join(Client, Letter.client_id == Client.id)
    if q:
        query = query.filter(or_(Client.name.ilike(f"%{q}%"), Client.city.ilike(f"%{q}%")))
    letters = query.order_by(Letter.created_on.desc()).all()
    clients = Client.query.order_by(Client.name.asc()).all()
    dolls = Doll.query.order_by(Doll.name.asc()).all()
    return render_template("letters_list.html", letters=letters, q=q, clients=clients, dolls=dolls)

@app.route("/letters/new", methods=["GET", "POST"])
def letters_new():
    clients = Client.query.order_by(Client.name.asc()).all()
    dolls = Doll.query.order_by(Doll.name.asc()).all()
    if request.method == "POST":
        client_id = request.form.get("client_id", "").strip()
        doll_id_raw = request.form.get("doll_id", "").strip()
        content = request.form.get("content", "").strip()
        if not client_id or not content:
            flash("Cliente y contenido son obligatorios.", "danger")
            return render_template("letter_form.html", clients=clients, dolls=dolls, letter=None)
        try:
            client_id = int(client_id)
        except ValueError:
            flash("Cliente inválido.", "danger")
            return render_template("letter_form.html", clients=clients, dolls=dolls, letter=None)

        chosen_doll = None
        if doll_id_raw == "auto" or not doll_id_raw:
            chosen_doll = suggest_auto_doll()
            if not chosen_doll:
                flash("No hay Dolls activas con menos de 5 cartas en proceso.", "danger")
                return render_template("letter_form.html", clients=clients, dolls=dolls, letter=None)
        else:
            try:
                doll_id = int(doll_id_raw)
                chosen_doll = Doll.query.get(doll_id)
            except ValueError:
                chosen_doll = None

        if not chosen_doll:
            flash("Debes seleccionar una Doll válida.", "danger")
            return render_template("letter_form.html", clients=clients, dolls=dolls, letter=None)

        if chosen_doll.in_process_count >= 5:
            flash("La Doll seleccionada ya tiene 5 cartas en proceso.", "danger")
            return render_template("letter_form.html", clients=clients, dolls=dolls, letter=None)

        letter = Letter(client_id=client_id, doll_id=chosen_doll.id, content=content, status="borrador")
        db.session.add(letter)
        db.session.commit()
        flash(f"Carta creada y asignada a {chosen_doll.name}.", "success")
        return redirect(url_for("letters_list"))
    return render_template("letter_form.html", clients=clients, dolls=dolls, letter=None)

@app.route("/letters/<int:id>")
def letters_detail(id):
    letter = Letter.query.get_or_404(id)
    return render_template("letter_detail.html", letter=letter)

@app.route("/letters/<int:id>/edit", methods=["GET", "POST"])
def letters_edit(id):
    letter = Letter.query.get_or_404(id)
    clients = Client.query.order_by(Client.name.asc()).all()
    dolls = Doll.query.order_by(Doll.name.asc()).all()
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        doll_id_raw = request.form.get("doll_id", "").strip()
        if not content:
            flash("El contenido no puede estar vacío.", "danger")
            return render_template("letter_form.html", clients=clients, dolls=dolls, letter=letter)

        # allow changing doll only if letter not sent
        if letter.status != "enviado":
            new_doll = None
            if doll_id_raw == "auto" or not doll_id_raw:
                new_doll = suggest_auto_doll()
            else:
                try:
                    new_doll = Doll.query.get(int(doll_id_raw))
                except Exception:
                    new_doll = None
            if not new_doll:
                flash("Debes seleccionar una Doll válida.", "danger")
                return render_template("letter_form.html", clients=clients, dolls=dolls, letter=letter)
            if new_doll.in_process_count >= 5 and (not letter.doll_id or new_doll.id != letter.doll_id):
                flash("La Doll seleccionada ya tiene 5 cartas en proceso.", "danger")
                return render_template("letter_form.html", clients=clients, dolls=dolls, letter=letter)
            letter.doll_id = new_doll.id

        letter.content = content
        db.session.commit()
        flash("Carta actualizada.", "success")
        return redirect(url_for("letters_detail", id=letter.id))
    return render_template("letter_form.html", clients=clients, dolls=dolls, letter=letter)

@app.route("/letters/<int:id>/delete", methods=["POST"])
def letters_delete(id):
    letter = Letter.query.get_or_404(id)
    if letter.status != "borrador":
        flash("Solo se pueden eliminar cartas en estado 'borrador'.", "danger")
        return redirect(url_for("letters_detail", id=letter.id))
    db.session.delete(letter)
    db.session.commit()
    flash("Carta eliminada.", "success")
    return redirect(url_for("letters_list"))

@app.route("/letters/<int:id>/advance", methods=["POST"])
def letters_advance(id):
    letter = Letter.query.get_or_404(id)
    if not can_advance(letter.status):
        flash("La carta ya está en 'enviado' y no puede avanzar más.", "warning")
        return redirect(url_for("letters_detail", id=id))
    new_status = next_status(letter.status)
    letter.status = new_status
    db.session.commit()
    flash(f"Estado actualizado a '{new_status}'.", "success")
    return redirect(url_for("letters_detail", id=id))

# ------------------------------
# Simple JSON API (bonus)
# ------------------------------
@app.route("/api/dolls")
def api_dolls():
    data = [
        {"id": d.id, "name": d.name, "age": d.age, "active": d.active, "in_process": d.in_process_count}
        for d in Doll.query.all()
    ]
    return jsonify(data)

@app.route("/api/clients")
def api_clients():
    data = [
        {"id": c.id, "name": c.name, "city": c.city, "reason": c.reason, "contact": c.contact}
        for c in Client.query.all()
    ]
    return jsonify(data)

@app.route("/api/letters")
def api_letters():
    data = [
        {"id": l.id, "client": l.client.name, "doll": l.doll.name if l.doll else None,
         "created_on": l.created_on.isoformat(), "status": l.status, "content": l.content}
        for l in Letter.query.all()
    ]
    return jsonify(data)

# ------------------------------
# App entry
# ------------------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
