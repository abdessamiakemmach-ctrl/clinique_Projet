# Clinique Projet - Plateforme de gestion clinique

Application web Flask pour la gestion d'une clinique:
- authentification par roles
- gestion des patients
- gestion des rendez-vous
- ordonnances et dossiers medicaux
- administration des comptes
- aide a la decision (score de risque + recommandations simples)

---

## 1) Fonctionnalites principales

### Acces et securite
- Connexion/deconnexion avec gestion de session (`Flask-Login`)
- Controle d'acces par role (`admin`, `medecin`, `secretaire`, `patient`)
- Journalisation des actions sensibles dans `AccessLog`
- Mot de passe stocke avec hash (`Flask-Bcrypt`)

### Donnees medicales
- Dossier patient avec informations personnelles
- Donnees sensibles chiffrees (Fernet): IMC, diabete, hypertension, etc.
- Calcul IMC depuis la fiche patient (poids + taille)
- Score de risque automatique base sur des regles simples:
  - age
  - IMC
  - diabete
  - hypertension

### Rappels "AI simple"
- Le dashboard medecin affiche:
  - score de risque
  - niveau de priorite
  - message d'aide a la decision
- Approche: regles metier explicites (pas de modele ML externe)

### Gestion rendez-vous
- Dashboard secretaire:
  - ajout d'un rendez-vous
  - confirmation / annulation
  - recherche par nom/prenom patient
  - detail d'un rendez-vous

### Administration
- Dashboard admin:
  - ajout de comptes
  - modification de comptes
  - suppression de comptes
  - consultation des logs recents
- Roles disponibles en creation/modification:
  - `medecin`
  - `secretaire`
  - `patient`

### Espace patient
- Inscription d'un nouveau patient via page publique
- Connexion patient et acces a son propre dossier

---

## 2) Stack technique

- Python 3.x
- Flask
- Flask-SQLAlchemy
- Flask-Login
- Flask-Bcrypt
- Flask-WTF
- PyMySQL
- cryptography (Fernet)
- MySQL (ex: WAMP)

Dependances exactes: `requirements.txt`

---

## 3) Structure du projet

```text
clinique_Projet/
├─ app.py
├─ models.py
├─ config.py
├─ seed_data.py
├─ schema.sql
├─ requirements.txt
├─ static/
│  └─ css/
│     └─ style.css
└─ templates/
   ├─ base.html
   ├─ index.html
   ├─ login.html
   ├─ register.html
   ├─ dashboard_admin.html
   ├─ dashboard_medecin.html
   ├─ dashboard_secretaire.html
   ├─ dashboard_patient.html
   ├─ patient_detail.html
   ├─ appointment_detail.html
   ├─ appointments.html
   ├─ new_prescription.html
   ├─ admin_user_edit.html
   ├─ 403.html
   └─ 404.html
```

---

## 4) Installation et lancement

## 4.1 Prerequis
- Python installe
- Serveur MySQL demarre
- Base accessible depuis votre machine

## 4.2 Installer les dependances

```bash
pip install -r requirements.txt
```

## 4.3 Configurer la base de donnees

Par defaut, `config.py` utilise:

```python
mysql+pymysql://root:@localhost/clinique_db
```

Vous pouvez surcharger via variable d'environnement:
- `DATABASE_URL`
- `SECRET_KEY`

Exemple (PowerShell):

```powershell
$env:DATABASE_URL="mysql+pymysql://root:@localhost/clinique_db"
```

## 4.4 Creer les tables

Les tables sont creees automatiquement au lancement (`db.create_all()`).

Vous pouvez aussi creer la base avec `schema.sql` si besoin (optionnel).

## 4.5 Lancer l'application

```bash
python app.py
```

Application accessible sur:
- [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## 5) Remplir la base (seed)

Script disponible: `seed_data.py`

Exemples:

```bash
python seed_data.py
python seed_data.py --patients 50 --appointments 300
python seed_data.py --seed 123
```

Options:
- `--patients` : nombre cible de patients
- `--appointments` : nombre cible de rendez-vous
- `--seed` : graine aleatoire

Le seed est re-executable et complete les donnees manquantes.

---

## 6) Comptes de test

Apres seed:

- `admin1 / admin123` (admin)
- `dr_sami / med123` (medecin)
- `dr_amal / med123` (medecin)
- `dr_youssef / med123` (medecin)
- `sec_lina / sec123` (secretaire)
- `sec_hana / sec123` (secretaire)
- `patient_001 ... patient_xxx / pat123` (patients)

---

## 7) Routes principales

### Public
- `GET /` : accueil
- `GET|POST /login` : connexion
- `GET|POST /register` : inscription patient

### Authentifie
- `GET /logout`
- `GET /dashboard`

### Patient / Medecin
- `GET /patient/<pid>` : detail patient

### Medecin
- `POST /patient/<pid>/donnees` : mise a jour donnees (IMC, facteurs)
- `GET|POST /prescription/new/<record_id>` : nouvelle ordonnance

### Secretaire / Medecin
- `GET /appointments`
- `GET /appointments/<appointment_id>` : detail rendez-vous

### Secretaire
- `POST /appointments/new`
- `POST /appointments/<appointment_id>/<new_status>`

### Admin
- `POST /admin/users/new`
- `GET|POST /admin/users/<user_id>/edit`
- `POST /admin/users/<user_id>/delete`

---

## 8) Regles de score de risque

Le score est calcule dans `Patient.score_risque()`:

- age > 60: `+1`
- IMC > 30: `+1`
- diabete: `+2`
- hypertension: `+2`

Interpretation:
- `0-1`: Faible
- `2-3`: Modere
- `>=4`: Eleve

Aide a la decision (`Patient.aide_decision()`):
- faible: routine
- modere: surveillance
- eleve: prioritaire

---

## 9) Securite et limites actuelles

Points deja en place:
- hash mot de passe
- chiffrement donnees sensibles
- controle d'acces par role
- logs des actions

Points a ameliorer pour production:
- remplacer les cles statiques (`SECRET_KEY`, `ENCRYPTION_KEY`) par variables securisees
- desactiver `debug=True`
- ajouter validation avancee des formulaires et messages d'erreur plus complets
- ajouter protections anti brute-force et politique de mot de passe forte
- mettre en place migrations (Alembic/Flask-Migrate) au lieu de `create_all()`

---

## 10) Depannage rapide

### "Identifiants invalides"
- verifier que le compte existe
- relancer seed:
  - `python seed_data.py --patients 50 --appointments 220`

### Erreur MySQL de connexion
- verifier que MySQL/WAMP est demarre
- verifier `DATABASE_URL` et les identifiants

### Styles non mis a jour
- refresh force navigateur: `Ctrl + F5`

### Port deja utilise
- arreter le process Flask existant puis relancer `python app.py`

---

## 11) Roadmap conseillee

- notifications email/SMS rendez-vous
- export PDF ordonnances / dossier patient
- pagination et filtres avances des tableaux
- audit admin avance (filtres, export)
- tests automatiques (unitaires + integration)
- deploiement production (gunicorn/uwsgi + reverse proxy)

---

## 12) Auteur / projet

Projet developpe pour la gestion clinique avec Flask.
Adaptez ce README a votre contexte (etablissement, equipe, politique securite, etc.).

