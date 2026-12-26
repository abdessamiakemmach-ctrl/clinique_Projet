#!/usr/bin/env python
"""
Script pour récupérer les noms d'utilisateurs sans afficher les mots de passe
"""
from app import app
from models import db, User

if __name__ == '__main__':
    with app.app_context():
        # Récupère tous les utilisateurs
        users = User.query.all()
        
        if not users:
            print("Aucun utilisateur trouvé dans la base de données.")
        else:
            print("\n" + "="*60)
            print("LISTE DES UTILISATEURS")
            print("="*60)
            print(f"{'ID':<5} {'Username':<20} {'Role':<15} {'Créé le':<20}")
            print("-"*60)
            
            for user in users:
                created_at = user.created_at.strftime("%Y-%m-%d %H:%M:%S") if user.created_at else "N/A"
                print(f"{user.id:<5} {user.username:<20} {user.role:<15} {created_at:<20}")
            
            print("="*60)
            print(f"Total: {len(users)} utilisateur(s)\n")
