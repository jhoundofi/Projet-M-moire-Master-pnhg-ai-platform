"""
SQLAlchemy models for the PNHG AI Platform.
"""
from . import db
from datetime import datetime
import uuid

class Utilisateur(db.Model):
    __tablename__ = 'utilisateur'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    nom = db.Column(db.String(100), nullable=False)
    prenom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    profil = db.Column(db.String(50), nullable=False)  # acheteur, investisseur, partenaire institutionnel, collaborateur interne
    departement = db.Column(db.String(100))
    poste = db.Column(db.String(100))
    profil_technique = db.Column(db.String(20))  # DEBUTANT, INTERMEDIAIRE, AVANCE
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)
    actif = db.Column(db.Boolean, default=True)

    # Relationships
    sessions = db.relationship('SessionChat', back_populates='utilisateur', lazy='dynamic')
    tickets = db.relationship('TicketIncident', back_populates='utilisateur', lazy='dynamic')

class SessionChat(db.Model):
    __tablename__ = 'session_chat'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('utilisateur.id'), nullable=False)
    chatbot = db.Column(db.String(1), nullable=False)  # 'A' or 'B'
    demarrage = db.Column(db.DateTime, default=datetime.utcnow)
    fin = db.Column(db.DateTime)
    nb_messages = db.Column(db.Integer, default=0)
    canal = db.Column(db.String(20))  # web, mobile, etc.

    # Relationships
    utilisateur = db.relationship('Utilisateur', back_populates='sessions')
    messages = db.relationship('Message', back_populates='session', lazy='dynamic', cascade='all, delete-orphan')
    escalades = db.relationship('Escalade', back_populates='session', lazy='dynamic')

class Message(db.Model):
    __tablename__ = 'message'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = db.Column(db.String(36), db.ForeignKey('session_chat.id'), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # 'user' or 'assistant'
    contenu_texte = db.Column(db.Text, nullable=False)
    horodatage = db.Column(db.DateTime, default=datetime.utcnow)
    score_confiance = db.Column(db.Float)  # For RAG confidence score
    nb_chunks = db.Column(db.Integer, default=0)
    duree_ms = db.Column(db.Integer)  # Response time in milliseconds

    # Relationships
    session = db.relationship('SessionChat', back_populates='messages')

class Document(db.Model):
    __tablename__ = 'document'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    titre = db.Column(db.String(255), nullable=False)
    type = db.Column(db.String(50))  # PDF, TXT, DOCX, etc.
    source_path = db.Column(db.String(500))
    date_creation = db.Column(db.DateTime)
    date_maj = db.Column(db.DateTime)
    niveau_confidentialite = db.Column(db.String(20))  # public, interne, confidentiel, secret
    nb_chunks = db.Column(db.Integer, default=0)
    statut_indexation = db.Column(db.String(20), default='pending')  # pending, indexed, failed

    # Relationships
    chunks = db.relationship('Chunk', back_populates='document', lazy='dynamic', cascade='all, delete-orphan')

class Chunk(db.Model):
    __tablename__ = 'chunk'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = db.Column(db.String(36), db.ForeignKey('document.id'), nullable=False)
    contenu_texte = db.Column(db.Text, nullable=False)
    # weaviate_vector_id will be stored in Weaviate, not in PostgreSQL
    position_dans_doc = db.Column(db.Integer)
    nb_tokens = db.Column(db.Integer)
    metadonnees_json = db.Column(db.JSON)  # Store metadata as JSON

    # Relationships
    document = db.relationship('Document', back_populates='chunks')

class TicketIncident(db.Model):
    __tablename__ = 'ticket_incident'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('utilisateur.id'), nullable=False)
    categorie = db.Column(db.String(20))  # LOGICIEL, MATERIEL, RESEAU, ACCES/COMPTE, AUTRE
    priorite = db.Column(db.String(10))  # P1, P2, P3
    description = db.Column(db.Text, nullable=False)
    statut = db.Column(db.String(20), default='ouvert')  # ouvert, en_cours, resolu, ferme
    technicien_id = db.Column(db.String(36), db.ForeignKey('utilisateur.id'))
    resolution = db.Column(db.Text)
    cree_a = db.Column(db.DateTime, default=datetime.utcnow)
    resolu_a = db.Column(db.DateTime)

    # Relationships
    utilisateur = db.relationship('Utilisateur', foreign_keys=[user_id], back_populates='tickets')
    technicien = db.relationship('Utilisateur', foreign_keys=[technicien_id])

class Escalade(db.Model):
    __tablename__ = 'escalade'

    id = db.Column(db.String(36), primary_key=lambda: str(uuid.uuid4()))
    session_id = db.Column(db.String(36), db.ForeignKey('session_chat.id'), nullable=False)
    motif = db.Column(db.String(100))
    agent_assign = db.Column(db.String(100))
    statut = db.Column(db.String(20), default='ouvert')
    cree_a = db.Column(db.DateTime, default=datetime.utcnow)
    resolu_a = db.Column(db.DateTime)

    # Relationships
    session = db.relationship('SessionChat', back_populates='escalades')

class AuditLog(db.Model):
    __tablename__ = 'audit_log'

    id = db.Column(db.String(36), primary_key=lambda: str(uuid.uuid4()))
    entite = db.Column(db.String(50))  # Name of the table/entity
    entite_id = db.Column(db.String(36))  # ID of the entity
    action = db.Column(db.String(50))  # CREATE, UPDATE, DELETE, etc.
    acteur = db.Column(db.String(36))  # user_id who performed the action
    horodatage = db.Column(db.DateTime, default=datetime.utcnow)
    ip_source = db.Column(db.String(45))  # IPv4 or IPv6
    donnees_avant = db.Column(db.JSON)  # JSON of data before change
    donnees_apres = db.Column(db.JSON)  # JSON of data after change