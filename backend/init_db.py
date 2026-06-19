"""
Initialize the database for the PNHG AI Platform.
Creates tables and inserts initial data if needed.
"""
from app import create_app, db
from models import Utilisateur, SessionChat, Message, Document, Chunk, TicketIncident, Escalade, AuditLog

def init_db():
    app = create_app()
    with app.app_context():
        # Create all tables
        db.create_all()
        print("Database tables created.")

        # Check if we have any users; if not, create a default admin user for testing
        if Utilisateur.query.count() == 0:
            admin = Utilisateur(
                id="11111111-1111-1111-1111-111111111111",
                nom="Admin",
                prenom="PNHG",
                email="admin@pnhg.local",
                profil="collaborateur interne",
                departement="IT",
                poste="Administrateur",
                profil_technique="AVANCE",
                actif=True
            )
            db.session.add(admin)
            db.session.commit()
            print("Default admin user created.")

        # Weaviate schema is created by the RAGService on initialization
        print("Database initialization complete.")

if __name__ == '__main__':
    init_db()