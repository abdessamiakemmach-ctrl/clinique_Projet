"""
Modèles SQLAlchemy pour la clinique.
Chiffrement des données sensibles via Fernet (cryptography).
"""
from datetime import date
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from flask_bcrypt import Bcrypt
from cryptography.fernet import Fernet
from flask import current_app
import json

db = SQLAlchemy()
bcrypt = Bcrypt()


def get_fernet():
    """Retourne l'objet Fernet à partir de la clé dans la config."""
    key = current_app.config['ENCRYPTION_KEY']
    return Fernet(key)


def chiffrer(texte: str) -> str:
    """Chiffre une chaîne et retourne le résultat en str."""
    if not texte:
        return texte
    return get_fernet().encrypt(texte.encode()).decode()


def dechiffrer(texte_chiffre: str) -> str:
    """Déchiffre une chaîne précédemment chiffrée."""
    if not texte_chiffre:
        return texte_chiffre
    try:
        return get_fernet().decrypt(texte_chiffre.encode()).decode()
    except Exception:
        return "[Erreur déchiffrement]"


# ─────────────────────────────────────────────
# Modèle Utilisateur
# ─────────────────────────────────────────────
class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role          = db.Column(db.Enum('medecin', 'secretaire', 'admin', 'patient'), nullable=False)
    created_at    = db.Column(db.DateTime, server_default=db.func.now())

    # Relations
    patients_link = db.relationship('Patient', backref='compte_patient', lazy=True)
    rendez_vous   = db.relationship('Appointment', backref='medecin', lazy=True,
                                    foreign_keys='Appointment.medecin_id')
    consultations = db.relationship('MedicalRecord', backref='medecin', lazy=True,
                                    foreign_keys='MedicalRecord.medecin_id')

    def set_password(self, mot_de_passe: str):
        self.password_hash = bcrypt.generate_password_hash(mot_de_passe).decode('utf-8')

    def check_password(self, mot_de_passe: str) -> bool:
        return bcrypt.check_password_hash(self.password_hash, mot_de_passe)

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


# ─────────────────────────────────────────────
# Modèle Patient
# ─────────────────────────────────────────────
class Patient(db.Model):
    __tablename__ = 'patients'

    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    nom              = db.Column(db.String(100), nullable=False)
    prenom           = db.Column(db.String(100), nullable=False)
    date_naissance   = db.Column(db.Date, nullable=False)
    telephone        = db.Column(db.String(20))
    # JSON chiffré : {"imc": 28.5, "diabete": true, "hypertension": false}
    donnees_sensibles = db.Column(db.Text)
    created_at       = db.Column(db.DateTime, server_default=db.func.now())

    # Relations
    rendez_vous   = db.relationship('Appointment', backref='patient', lazy=True,
                                    foreign_keys='Appointment.patient_id')
    dossiers      = db.relationship('MedicalRecord', backref='patient', lazy=True,
                                    foreign_keys='MedicalRecord.patient_id')

    @property
    def age(self) -> int:
        """Calcule l'âge à partir de la date de naissance."""
        aujourd_hui = date.today()
        return aujourd_hui.year - self.date_naissance.year - (
            (aujourd_hui.month, aujourd_hui.day) <
            (self.date_naissance.month, self.date_naissance.day)
        )

    def get_donnees(self) -> dict:
        """Déchiffre et retourne les données sensibles sous forme de dict."""
        if not self.donnees_sensibles:
            return {}
        try:
            return json.loads(dechiffrer(self.donnees_sensibles))
        except Exception:
            return {}

    def set_donnees(self, data: dict):
        """Chiffre et stocke les données sensibles."""
        self.donnees_sensibles = chiffrer(json.dumps(data))

    def score_risque(self) -> dict:
        """
        Calcule un score de risque simple basé sur des règles Python (IA légère).
        Règles :
          - Âge > 60        → +1 point
          - IMC > 30        → +1 point
          - Diabète         → +2 points
          - Hypertension    → +2 points
        Résultat : {"score": int, "niveau": "faible"|"modéré"|"élevé", "classe": "success"|"warning"|"danger"}
        """
        score = 0
        donnees = self.get_donnees()

        if self.age > 60:
            score += 1
        if donnees.get('imc', 0) > 30:
            score += 1
        if donnees.get('diabete', False):
            score += 2
        if donnees.get('hypertension', False):
            score += 2

        if score <= 1:
            niveau, classe = "Faible", "success"
        elif score <= 3:
            niveau, classe = "Modéré", "warning"
        else:
            niveau, classe = "Élevé", "danger"

        return {"score": score, "niveau": niveau, "classe": classe}

    def aide_decision(self) -> dict:
        """
        Retourne une aide a la decision basique basee sur le score de risque.
        """
        rs = self.score_risque()
        if rs["score"] <= 1:
            return {
                "priorite": "Routine",
                "message": "Suivi standard recommande.",
                "classe": "success",
            }
        if rs["score"] <= 3:
            return {
                "priorite": "Surveillance",
                "message": "Planifier un suivi rapproche.",
                "classe": "warning",
            }
        return {
            "priorite": "Prioritaire",
            "message": "Evaluation medicale rapide conseillee.",
            "classe": "danger",
        }

    def nom_complet(self) -> str:
        return f"{self.prenom} {self.nom}"

    def __repr__(self):
        return f'<Patient {self.nom_complet()}>'


# ─────────────────────────────────────────────
# Modèle Rendez-vous
# ─────────────────────────────────────────────
class Appointment(db.Model):
    __tablename__ = 'appointments'

    id         = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    medecin_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date_heure = db.Column(db.DateTime, nullable=False)
    statut     = db.Column(db.Enum('en attente', 'confirmé', 'annulé'),
                           default='en attente')
    motif      = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    def badge_statut(self) -> str:
        """Retourne la classe Bootstrap pour le badge de statut."""
        mapping = {
            'confirmé':   'success',
            'en attente': 'warning',
            'annulé':     'danger'
        }
        return mapping.get(self.statut, 'secondary')


# ─────────────────────────────────────────────
# Modèle Dossier Médical
# ─────────────────────────────────────────────
class MedicalRecord(db.Model):
    __tablename__ = 'medical_records'

    id                 = db.Column(db.Integer, primary_key=True)
    patient_id         = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    medecin_id         = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    notes              = db.Column(db.Text)
    date_consultation  = db.Column(db.DateTime, server_default=db.func.now())

    # Relation vers les ordonnances
    ordonnances = db.relationship('Prescription', backref='dossier', lazy=True,
                                  cascade='all, delete-orphan')


# ─────────────────────────────────────────────
# Modèle Ordonnance
# ─────────────────────────────────────────────
class Prescription(db.Model):
    __tablename__ = 'prescriptions'

    id                = db.Column(db.Integer, primary_key=True)
    medical_record_id = db.Column(db.Integer, db.ForeignKey('medical_records.id'), nullable=False)
    contenu           = db.Column(db.Text, nullable=False)  # Contenu de l'ordonnance
    date_creation     = db.Column(db.DateTime, server_default=db.func.now())


# ─────────────────────────────────────────────
# Modèle Log d'accès (sécurité)
# ─────────────────────────────────────────────
class AccessLog(db.Model):
    __tablename__ = 'access_logs'

    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    action      = db.Column(db.String(200), nullable=False)
    created_at  = db.Column(db.DateTime, server_default=db.func.now())

    utilisateur = db.relationship('User', backref='logs', lazy=True)
