"""
Remplit la base de données avec un jeu de données réaliste (20-50 patients).
Usage:
    python seed_data.py
    python seed_data.py --patients 50 --appointments 300
    python seed_data.py --seed 123
"""

import argparse
import random
from datetime import date, datetime, timedelta

from app import app
from models import db, User, Patient, Appointment, MedicalRecord, Prescription, AccessLog

TARGET_PATIENTS = 35
TARGET_APPOINTMENTS = 140
RANDOM_SEED = 42

PRENOMS = [
    "Ali", "Sara", "Yasmine", "Nadia", "Karim", "Amina", "Mehdi", "Salma",
    "Anas", "Imane", "Hicham", "Nour", "Souad", "Rachid", "Lina", "Omar",
]
NOMS = [
    "Benali", "Mansouri", "Alaoui", "El Idrissi", "Amrani", "Berrada",
    "Tazi", "Fassi", "Chraibi", "Ouahbi", "Kabbaj", "Lahlou",
]
MOTIFS = [
    "Controle general",
    "Suivi diabete",
    "Suivi hypertension",
    "Douleurs thoraciques",
    "Bilan annuel",
    "Renouvellement ordonnance",
    "Consultation preventive",
]
NOTES = [
    "Etat general stable.",
    "Patient conseille sur alimentation et activite physique.",
    "A surveiller sur les prochaines semaines.",
    "Bonne adherence au traitement en cours.",
]
PRESCRIPTIONS = [
    "Paracetamol 1g - 1 comprime si douleur, max 3/jour pendant 5 jours.",
    "Metformine 500mg - 1 comprime matin et soir pendant 30 jours.",
    "Amlodipine 5mg - 1 comprime chaque matin pendant 30 jours.",
    "Vitamine D - 1 capsule/semaine pendant 8 semaines.",
]


def get_or_create_user(username, role, password):
    user = User.query.filter_by(username=username).first()
    if user:
        return user
    user = User(username=username, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    return user


def create_patient_with_user(index):
    username = f"patient_{index:03d}"
    user = get_or_create_user(username, "patient", "pat123")

    existing = Patient.query.filter_by(user_id=user.id).first()
    if existing:
        return existing

    prenom = random.choice(PRENOMS)
    nom = random.choice(NOMS)
    year = random.randint(1955, 2006)
    month = random.randint(1, 12)
    day = random.randint(1, 28)
    patient = Patient(
        user_id=user.id,
        nom=nom,
        prenom=prenom,
        date_naissance=date(year, month, day),
        telephone=f"06{index:08d}"[-10:],
    )
    patient.set_donnees(
        {
            "imc": round(random.uniform(18.0, 37.0), 1),
            "diabete": random.random() < 0.25,
            "hypertension": random.random() < 0.30,
        }
    )
    db.session.add(patient)
    db.session.flush()
    return patient


def get_existing_patient_indices():
    indices = set()
    users = User.query.filter(User.username.like("patient\\_%", escape="\\")).all()
    for user in users:
        suffix = user.username.replace("patient_", "", 1)
        if suffix.isdigit():
            indices.add(int(suffix))
    return indices


def ensure_medical_record(patient, medecins):
    if MedicalRecord.query.filter_by(patient_id=patient.id).first():
        return
    doctor = random.choice(medecins)
    record = MedicalRecord(
        patient_id=patient.id,
        medecin_id=doctor.id,
        notes=random.choice(NOTES),
    )
    db.session.add(record)
    db.session.flush()
    db.session.add(
        Prescription(
            medical_record_id=record.id,
            contenu=random.choice(PRESCRIPTIONS),
        )
    )


def add_bulk_appointments(patients, medecins, target_appointments):
    current = Appointment.query.count()
    to_create = max(0, target_appointments - current)
    if to_create == 0:
        return 0

    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    statuses = ["en attente", "confirmé", "annulé"]
    weights = [0.5, 0.35, 0.15]
    created = 0

    for _ in range(to_create):
        patient = random.choice(patients)
        doctor = random.choice(medecins)
        day_offset = random.randint(-14, 56)  # 2 semaines passees + 8 semaines futures
        hour = random.choice([8, 9, 10, 11, 14, 15, 16, 17])
        appointment_dt = (now + timedelta(days=day_offset)).replace(hour=hour)

        db.session.add(
            Appointment(
                patient_id=patient.id,
                medecin_id=doctor.id,
                date_heure=appointment_dt,
                statut=random.choices(statuses, weights=weights, k=1)[0],
                motif=random.choice(MOTIFS),
            )
        )
        created += 1

    return created


def seed(target_patients=TARGET_PATIENTS, target_appointments=TARGET_APPOINTMENTS, random_seed=RANDOM_SEED):
    random.seed(random_seed)
    with app.app_context():
        db.create_all()

        # Comptes staff
        admin = get_or_create_user("admin1", "admin", "admin123")
        get_or_create_user("sec_lina", "secretaire", "sec123")
        get_or_create_user("sec_hana", "secretaire", "sec123")
        medecin_1 = get_or_create_user("dr_sami", "medecin", "med123")
        medecin_2 = get_or_create_user("dr_amal", "medecin", "med123")
        medecin_3 = get_or_create_user("dr_youssef", "medecin", "med123")
        medecins = [medecin_1, medecin_2, medecin_3]

        # Patients
        existing_indices = get_existing_patient_indices()
        for i in range(1, target_patients + 1):
            if i not in existing_indices:
                create_patient_with_user(i)

        patients = Patient.query.all()

        # Dossiers + ordonnances
        for patient in patients:
            ensure_medical_record(patient, medecins)

        # Rendez-vous
        created_appointments = add_bulk_appointments(patients, medecins, target_appointments)

        # Logs de seed
        db.session.add(
            AccessLog(
                user_id=admin.id,
                action=f"seed_bulk_patients_{len(patients)}_appointments_plus_{created_appointments}",
            )
        )

        db.session.commit()

        print("Base remplie avec succes.")
        print(f"- Patients totaux: {Patient.query.count()}")
        print(f"- Rendez-vous totaux: {Appointment.query.count()}")
        print(f"- Dossiers medicaux: {MedicalRecord.query.count()}")
        print(f"- Ordonnances: {Prescription.query.count()}")
        print("Comptes staff de test:")
        print("- admin1 / admin123 (admin)")
        print("- dr_sami / med123 (medecin)")
        print("- dr_amal / med123 (medecin)")
        print("- dr_youssef / med123 (medecin)")
        print("- sec_lina / sec123 (secretaire)")
        print("- sec_hana / sec123 (secretaire)")
        patient_users = User.query.filter(User.username.like("patient\\_%", escape="\\")).count()
        print(f"Comptes patients de test: patient_001 ... patient_{patient_users:03d} (mot de passe: pat123)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed de la base clinique.")
    parser.add_argument(
        "--patients",
        type=int,
        default=TARGET_PATIENTS,
        help=f"Nombre cible de patients (defaut: {TARGET_PATIENTS}).",
    )
    parser.add_argument(
        "--appointments",
        type=int,
        default=TARGET_APPOINTMENTS,
        help=f"Nombre cible de rendez-vous (defaut: {TARGET_APPOINTMENTS}).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=RANDOM_SEED,
        help=f"Graine aleatoire (defaut: {RANDOM_SEED}).",
    )
    args = parser.parse_args()

    if args.patients < 1:
        raise SystemExit("--patients doit etre >= 1.")
    if args.appointments < 0:
        raise SystemExit("--appointments doit etre >= 0.")

    seed(
        target_patients=args.patients,
        target_appointments=args.appointments,
        random_seed=args.seed,
    )
