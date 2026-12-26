import os
from cryptography.fernet import Fernet

class Config:
    # Clé secrète pour les sessions et CSRF
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'une_cle_secrete_tres_complexe_123!'
    
    # Configuration MySQL via WAMP (localhost par défaut)
    # Remplacer 'root' et '' par vos identifiants si différents
    # For development, using SQLite instead of MySQL
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///clinique.db'
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Clé de chiffrement pour les données sensibles (AES via Fernet)
    # En production, cette clé DOIT être stockée de manière sécurisée (variables d'environnement)
    # Pour le dev, on génère une clé statique (ne pas faire en prod !)
    ENCRYPTION_KEY = b'G-8gC2uG7kHwL-gL5V6c8g_M2K1S7n_P5z5x-Q8T4Uo='
