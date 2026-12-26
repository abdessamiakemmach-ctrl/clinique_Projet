"""
Application Flask principale pour la gestion de dossiers médicaux.
Comprend l'authentification, les contrôles d'accès par rôle, et quelques routes
essentielles (dashboard, patients, rendez‑vous, ordonnance).
"""
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, DateField
from wtforms.validators import DataRequired, Length
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from config import Config
from models import db, bcrypt, User, Patient, Appointment, MedicalRecord, Prescription, AccessLog

app = Flask(__name__)
app.config.from_object(Config)

# Initialise extensions
db.init_app(app)
bcrypt.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# ---------------------------------------------------------------------------
# Gestion du login
# ---------------------------------------------------------------------------
class LoginForm(FlaskForm):
    username = StringField('Nom d\'utilisateur', validators=[DataRequired()])
    password = PasswordField('Mot de passe', validators=[DataRequired()])
    submit = SubmitField('Se connecter')


class RegisterPatientForm(FlaskForm):
    username = StringField('Nom d\'utilisateur', validators=[DataRequired(), Length(min=3, max=50)])
    password = PasswordField('Mot de passe', validators=[DataRequired(), Length(min=4, max=100)])
    nom = StringField('Nom', validators=[DataRequired(), Length(max=100)])
    prenom = StringField('Prenom', validators=[DataRequired(), Length(max=100)])
    date_naissance = DateField('Date de naissance', validators=[DataRequired()], format='%Y-%m-%d')
    telephone = StringField('Telephone', validators=[Length(max=20)])
    submit = SubmitField('Creer mon compte patient')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------------------------------------------------------------------
# Décorateur de contrôle d'accès par rôle
# ---------------------------------------------------------------------------
def role_required(*roles):
    def wrapper(fn):
        @wraps(fn)
        @login_required
        def decorated_view(*args, **kwargs):
            if current_user.role not in roles:
                flash('Accès refusé : rôle insuffisant.', 'danger')
                abort(403)
            return fn(*args, **kwargs)
        return decorated_view
    return wrapper

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash('Connexion réussie !', 'success')
            # Log d'accès
            log = AccessLog(user_id=user.id, action='login')
            db.session.add(log)
            db.session.commit()
            return redirect(url_for('dashboard'))
        flash('Identifiants invalides.', 'danger')
    return render_template('login.html', form=form)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    form = RegisterPatientForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash("Ce nom d'utilisateur existe deja.", 'warning')
            return render_template('register.html', form=form)

        new_user = User(username=form.username.data.strip(), role='patient')
        new_user.set_password(form.password.data)
        db.session.add(new_user)
        db.session.flush()

        patient = Patient(
            user_id=new_user.id,
            nom=form.nom.data.strip(),
            prenom=form.prenom.data.strip(),
            date_naissance=form.date_naissance.data,
            telephone=form.telephone.data.strip() if form.telephone.data else None
        )
        db.session.add(patient)
        db.session.add(AccessLog(user_id=new_user.id, action='register_patient'))
        db.session.commit()

        flash('Compte patient cree avec succes. Vous pouvez maintenant vous connecter.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    # Log d'accès
    log = AccessLog(user_id=current_user.id, action='logout')
    db.session.add(log)
    db.session.commit()
    logout_user()
    flash('Déconnexion effectuée.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Différents tableau de bord selon le rôle
    if current_user.role == 'medecin':
        patients = Patient.query.all()
        return render_template('dashboard_medecin.html', patients=patients)
    if current_user.role == 'secretaire':
        search_query = request.args.get('q', '').strip()
        appointments_query = Appointment.query.join(Patient)
        if search_query:
            terms = [term for term in search_query.split() if term]
            for term in terms:
                like_pattern = f'%{term}%'
                appointments_query = appointments_query.filter(
                    or_(
                        Patient.nom.ilike(like_pattern),
                        Patient.prenom.ilike(like_pattern)
                    )
                )
        appointments = appointments_query.order_by(Appointment.date_heure).all()
        patients = Patient.query.order_by(Patient.nom, Patient.prenom).all()
        medecins = User.query.filter_by(role='medecin').order_by(User.username).all()
        return render_template(
            'dashboard_secretaire.html',
            appointments=appointments,
            patients=patients,
            medecins=medecins,
            search_query=search_query
        )
    if current_user.role == 'admin':
        users = User.query.all()
        logs = AccessLog.query.order_by(AccessLog.created_at.desc()).limit(20).all()
        available_roles = ['medecin', 'secretaire', 'patient']
        return render_template(
            'dashboard_admin.html',
            users=users,
            logs=logs,
            available_roles=available_roles
        )
    # patient
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    return render_template('dashboard_patient.html', patient=patient)

# ---------------------------------------------------------------------------
# Gestion des patients (médecin & patient)
# ---------------------------------------------------------------------------
@app.route('/patient/<int:pid>')
@role_required('medecin', 'patient')
def patient_detail(pid):
    patient = Patient.query.get_or_404(pid)
    # Un patient ne peut voir que son propre dossier
    if current_user.role == 'patient' and patient.user_id != current_user.id:
        abort(403)
    # Journal d'accès
    db.session.add(AccessLog(user_id=current_user.id,
                             action=f'view_patient_{pid}'))
    db.session.commit()
    return render_template('patient_detail.html', patient=patient)


@app.route('/patient/<int:pid>/donnees', methods=['POST'])
@role_required('medecin')
def update_patient_donnees(pid):
    patient = Patient.query.get_or_404(pid)
    poids_raw = request.form.get('poids', '').strip().replace(',', '.')
    taille_raw = request.form.get('taille', '').strip().replace(',', '.')
    diabete = request.form.get('diabete') == 'on'
    hypertension = request.form.get('hypertension') == 'on'

    try:
        poids = float(poids_raw)
        taille_cm = float(taille_raw)
        if poids <= 0 or taille_cm <= 0:
            raise ValueError
    except ValueError:
        flash('Veuillez saisir un poids et une taille valides.', 'danger')
        return redirect(url_for('patient_detail', pid=pid))

    taille_m = taille_cm / 100.0
    imc = round(poids / (taille_m * taille_m), 1)

    patient.set_donnees(
        {
            'poids': poids,
            'taille': taille_cm,
            'imc': imc,
            'diabete': diabete,
            'hypertension': hypertension,
        }
    )
    db.session.add(patient)
    db.session.add(
        AccessLog(
            user_id=current_user.id,
            action=f'update_patient_metrics_{pid}_imc_{imc}'
        )
    )
    db.session.commit()
    flash(f'Donnees mises a jour. IMC calcule: {imc}', 'success')
    return redirect(url_for('patient_detail', pid=pid))

# ---------------------------------------------------------------------------
# Rendez‑vous (secrétaire et médecin)
# ---------------------------------------------------------------------------
@app.route('/appointments')
@role_required('secretaire', 'medecin')
def appointments_list():
    appointments = Appointment.query.order_by(Appointment.date_heure).all()
    return render_template('appointments.html', appointments=appointments)


@app.route('/appointments/<int:appointment_id>/<string:new_status>', methods=['POST'])
@role_required('secretaire')
def update_appointment_status(appointment_id, new_status):
    allowed_statuses = {'confirmé', 'annulé'}
    if new_status not in allowed_statuses:
        abort(404)

    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.statut = new_status
    db.session.add(
        AccessLog(
            user_id=current_user.id,
            action=f'update_appointment_{appointment_id}_{new_status}'
        )
    )
    db.session.commit()
    flash('Statut du rendez-vous mis à jour.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/appointments/new', methods=['POST'])
@role_required('secretaire')
def create_appointment():
    patient_id = request.form.get('patient_id', type=int)
    medecin_id = request.form.get('medecin_id', type=int)
    date_heure_raw = request.form.get('date_heure', '').strip()
    motif = request.form.get('motif', '').strip()

    if not patient_id or not medecin_id or not date_heure_raw:
        flash('Veuillez remplir tous les champs obligatoires du rendez-vous.', 'danger')
        return redirect(url_for('dashboard'))

    patient = Patient.query.get(patient_id)
    medecin = User.query.filter_by(id=medecin_id, role='medecin').first()
    if not patient or not medecin:
        flash('Patient ou medecin invalide.', 'danger')
        return redirect(url_for('dashboard'))

    try:
        date_heure = datetime.strptime(date_heure_raw, '%Y-%m-%dT%H:%M')
    except ValueError:
        flash('Format de date/heure invalide.', 'danger')
        return redirect(url_for('dashboard'))

    new_appointment = Appointment(
        patient_id=patient.id,
        medecin_id=medecin.id,
        date_heure=date_heure,
        statut='en attente',
        motif=motif or None
    )
    db.session.add(new_appointment)
    db.session.flush()
    db.session.add(
        AccessLog(
            user_id=current_user.id,
            action=f'create_appointment_{new_appointment.id}'
        )
    )
    db.session.commit()
    flash('Rendez-vous ajoute avec succes.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/appointments/<int:appointment_id>')
@role_required('secretaire', 'medecin')
def appointment_detail(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    db.session.add(
        AccessLog(
            user_id=current_user.id,
            action=f'view_appointment_{appointment_id}'
        )
    )
    db.session.commit()
    return render_template('appointment_detail.html', appointment=appointment)


# ---------------------------------------------------------------------------
# Administration des comptes
# ---------------------------------------------------------------------------
@app.route('/admin/users/new', methods=['POST'])
@role_required('admin')
def admin_create_user():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    role = request.form.get('role', '').strip()
    allowed_roles = {'medecin', 'secretaire', 'patient'}

    if not username or not password or role not in allowed_roles:
        flash('Veuillez renseigner un nom utilisateur, un mot de passe et un role valide.', 'danger')
        return redirect(url_for('dashboard'))

    if User.query.filter_by(username=username).first():
        flash("Ce nom d'utilisateur existe deja.", 'warning')
        return redirect(url_for('dashboard'))

    new_user = User(username=username, role=role)
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.flush()
    db.session.add(
        AccessLog(
            user_id=current_user.id,
            action=f'admin_create_user_{new_user.id}_{role}'
        )
    )
    db.session.commit()
    flash('Compte utilisateur cree avec succes.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/admin/users/<int:user_id>/edit', methods=['GET', 'POST'])
@role_required('admin')
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)
    editable_roles = ['medecin', 'secretaire', 'patient']

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        role = request.form.get('role', '').strip()
        password = request.form.get('password', '').strip()

        if user.role == 'admin':
            role = 'admin'

        if not username or (user.role != 'admin' and role not in editable_roles):
            flash('Nom utilisateur ou role invalide.', 'danger')
            return redirect(url_for('admin_edit_user', user_id=user.id))

        user.username = username
        user.role = role
        if password:
            user.set_password(password)

        try:
            db.session.add(user)
            db.session.add(
                AccessLog(
                    user_id=current_user.id,
                    action=f'admin_edit_user_{user.id}_{role}'
                )
            )
            db.session.commit()
            flash('Compte modifie avec succes.', 'success')
            return redirect(url_for('dashboard'))
        except IntegrityError:
            db.session.rollback()
            flash("Ce nom d'utilisateur est deja utilise.", 'warning')
            return redirect(url_for('admin_edit_user', user_id=user.id))

    return render_template('admin_user_edit.html', user=user, available_roles=editable_roles)


@app.route('/admin/users/<int:user_id>/delete', methods=['POST'])
@role_required('admin')
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)

    if user.id == current_user.id:
        flash('Vous ne pouvez pas supprimer votre propre compte admin.', 'danger')
        return redirect(url_for('dashboard'))

    username = user.username
    db.session.delete(user)
    db.session.add(
        AccessLog(
            user_id=current_user.id,
            action=f'admin_delete_user_{user_id}_{username}'
        )
    )
    db.session.commit()
    flash('Compte supprime avec succes.', 'success')
    return redirect(url_for('dashboard'))

# ---------------------------------------------------------------------------
# Ordonnances (médecin)
# ---------------------------------------------------------------------------
@app.route('/prescription/new/<int:record_id>', methods=['GET', 'POST'])
@role_required('medecin')
def new_prescription(record_id):
    record = MedicalRecord.query.get_or_404(record_id)
    if request.method == 'POST':
        contenu = request.form.get('contenu')
        if contenu:
            presc = Prescription(medical_record_id=record.id, contenu=contenu)
            db.session.add(presc)
            db.session.commit()
            flash('Ordonnance enregistrée.', 'success')
            return redirect(url_for('patient_detail', pid=record.patient_id))
    return render_template('new_prescription.html', record=record)

# ---------------------------------------------------------------------------
# Erreurs
# ---------------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(e):
    return render_template('403.html'), 403

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

# ---------------------------------------------------------------------------
# Lancement
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    # Crée les tables si besoin (développement uniquement)
    with app.app_context():
        db.create_all()
    app.run(debug=True)
