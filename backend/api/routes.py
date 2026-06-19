"""
API routes for the PNHG AI Platform.
Defines endpoints for Chatbot A (external) and Chatbot B (IT internal).
"""
from flask import Blueprint, request, jsonify, session as flask_session
from flask import current_app as app
import uuid
from datetime import datetime
import json

from models import db, Utilisateur, SessionChat, Message, TicketIncident, Escalade, AuditLog
from services.rag_service import rag_service

bp = Blueprint('api', __name__)

# Helper functions
def generate_uuid():
    return str(uuid.uuid4())

def log_audit(entity, entity_id, action, acteur=None, donnees_avant=None, donnees_apres=None):
    """Log an action to the audit trail."""
    audit_log = AuditLog(
        entite=entity,
        entite_id=entity_id,
        action=action,
        acteur=acteur or (flask_session.get('user_id') if 'user_id' in flask_session else None),
        donnees_avant=json.dumps(donnees_avant) if donnees_avant else None,
        donnees_apres=json.dumps(donnees_apres) if donnees_apres else None
    )
    db.session.add(audit_log)
    db.session.commit()

# Chatbot A endpoints (external)
@bp.route('/chatbot-a/message', methods=['POST'])
def chatbot_a_message():
    """
    Handle a message from Chatbot A (external users).
    Expected JSON: {
        "user_info": {  # Optional if user is known
            "nom": "...",
            "prenom": "...",
            "email": "...",
            "profil": "acheteur|investisseur|partenaire institutionnel"
        },
        "message": "User's question",
        "session_id": "Optional existing session ID"
    }
    """
    data = request.get_json()
    if not data or 'message' not in data:
        return jsonify({"error": "Message is required"}), 400

    user_info = data.get('user_info', {})
    message_text = data['message']
    session_id = data.get('session_id')

    # Get or create user
    utilisateur = None
    if user_info.get('email'):
        utilisateur = Utilisateur.query.filter_by(email=user_info['email']).first()
    if not utilisateur and user_info:
        # Create new user
        utilisateur = Utilisateur(
            id=generate_uuid(),
            nom=user_info.get('nom', ''),
            prenom=user_info.get('prenom', ''),
            email=user_info.get('email', ''),
            profil=user_info.get('profil', 'acheteur'),  # default to acheteur
            actif=True
        )
        db.session.add(utilisateur)
        db.session.commit()
        log_audit('utilisateur', utilisateur.id, 'CREATE', utilisateur.id, None, {
            'nom': utilisateur.nom,
            'prenom': utilisateur.prenom,
            'email': utilisateur.email,
            'profil': utilisateur.profil
        })

    # If still no user, create an anonymous user
    if not utilisateur:
        utilisateur = Utilisateur(
            id=generate_uuid(),
            nom='Anonymous',
            prenom='User',
            email=f'anonymous-{generate_uuid()}@example.com',
            profil='acheteur',
            actif=True
        )
        db.session.add(utilisateur)
        db.session.commit()
        log_audit('utilisateur', utilisateur.id, 'CREATE', utilisateur.id, None, {
            'nom': utilisateur.nom,
            'prenom': utilisateur.prenom,
            'email': utilisateur.email,
            'profil': utilisateur.profil
        })

    # Get or create session
    session_chat = None
    if session_id:
        session_chat = SessionChat.query.filter_by(id=session_id, user_id=utilisateur.id).first()
    if not session_chat:
        session_chat = SessionChat(
            id=generate_uuid(),
            user_id=utilisateur.id,
            chatbot='A',
            canal=request.headers.get('User-Agent', 'web')
        )
        db.session.add(session_chat)
        db.session.commit()
        log_audit('session_chat', session_chat.id, 'CREATE', utilisateur.id, None, {
            'user_id': utilisateur.id,
            'chatbot': session_chat.chatbot,
            'canal': session_chat.canal
        })

    # Save user message
    user_message = Message(
        id=generate_uuid(),
        session_id=session_chat.id,
        role='user',
        contenu_texte=message_text
    )
    db.session.add(user_message)
    db.session.commit()
    log_audit('message', user_message.id, 'CREATE', utilisateur.id, None, {
        'session_id': session_chat.id,
        'role': user_message.role,
        'contenu_texte': user_message.contenu_texte[:100]  # truncate for log
    })

    # Update session message count
    session_chat.nb_messages += 1
    db.session.commit()

    # Process with RAG pipeline
    start_time = datetime.utcnow()

    # Search for relevant chunks
    # Determine tenant based on user profile or default
    tenant = "default"  # In a real app, we might map profil to tenant
    chunks = rag_service.search_similar_chunks(message_text, tenant=tenant, limit=5)

    # Calculate confidence score
    confidence_score = rag_service.calculate_confidence_score(chunks)

    # Generate response
    response_text = rag_service.generate_response(message_text, chunks, stream=False)

    end_time = datetime.utcnow()
    duration_ms = int((end_time - start_time).total_seconds() * 1000)

    # Save assistant message
    assistant_message = Message(
        id=generate_uuid(),
        session_id=session_chat.id,
        role='assistant',
        contenu_texte=response_text,
        score_confiance=confidence_score,
        nb_chunks=len(chunks),
        duree_ms=duration_ms
    )
    db.session.add(assistant_message)
    db.session.commit()
    log_audit('message', assistant_message.id, 'CREATE', utilisateur.id, None, {
        'session_id': session_chat.id,
        'role': assistant_message.role,
        'score_confiance': assistant_message.score_confiance,
        'duree_ms': assistant_message.duree_ms
    })

    # Update session message count
    session_chat.nb_messages += 1
    session_chat.horodatage_fin = datetime.utcnow()  # Update last activity
    db.session.commit()

    # Check if confidence score is below threshold for escalation
    escalation_needed = confidence_score < 0.65
    escalation_info = None
    if escalation_needed:
        # Create escalation record
        escalation = Escalade(
            id=generate_uuid(),
            session_id=session_chat.id,
            motif="Low confidence score",
            agent_assign="",  # To be assigned by human
            statut="ouvert"
        )
        db.session.add(escalation)
        db.session.commit()
        log_audit('escalade', escalation.id, 'CREATE', utilisateur.id, None, {
            'session_id': session_chat.id,
            'motif': escalation.motif,
            'statut': escalation.statut
        })

        escalation_info = {
            "escalation_id": escalation.id,
            "message": "Confiance faible. Une escalade vers un agent humain a été proposée."
        }

    # Prepare response
    response = {
        "session_id": session_chat.id,
        "message": response_text,
        "confidence_score": confidence_score,
        "escalation_needed": escalation_needed,
        "escalation_info": escalation_info,
        "timestamp": assistant_message.horodatage.isoformat()
    }

    return jsonify(response), 200

# Chatbot B endpoints (internal IT support)
@bp.route('/chatbot-b/message', methods=['POST'])
def chatbot_b_message():
    """
    Handle a message from Chatbot B (internal IT support).
    Expected JSON: {
        "user_info": {  # Should include internal user details
            "nom": "...",
            "prenom": "...",
            "email": "...",
            "profil": "collaborateur interne",
            "departement": "...",
            "poste": "...",
            "profil_technique": "DEBUTANT|INTERMEDIAIRE|AVANCE"
        },
        "message": "User's IT issue description",
        "session_id": "Optional existing session ID"
    }
    """
    data = request.get_json()
    if not data or 'message' not in data:
        return jsonify({"error": "Message is required"}), 400

    user_info = data.get('user_info', {})
    message_text = data['message']
    session_id = data.get('session_id')

    # Validate that user is internal (profil should be collaborateur interne)
    # For simplicity, we'll allow any user but log accordingly

    # Get or create user
    utilisateur = None
    if user_info.get('email'):
        utilisateur = Utilisateur.query.filter_by(email=user_info['email']).first()
    if not utilisateur and user_info:
        # Create new user
        utilisateur = Utilisateur(
            id=generate_uuid(),
            nom=user_info.get('nom', ''),
            prenom=user_info.get('prenom', ''),
            email=user_info.get('email', ''),
            profil=user_info.get('profil', 'collaborateur interne'),
            departement=user_info.get('departement'),
            poste=user_info.get('poste'),
            profil_technique=user_info.get('profil_technique', 'DEBUTANT'),
            actif=True
        )
        db.session.add(utilisateur)
        db.session.commit()
        log_audit('utilisateur', utilisateur.id, 'CREATE', utilisateur.id, None, {
            'nom': utilisateur.nom,
            'prenom': utilisateur.prenom,
            'email': utilisateur.email,
            'profil': utilisateur.profil,
            'departement': utilisateur.departement,
            'poste': utilisateur.poste,
            'profil_technique': utilisateur.profil_technique
        })

    # If still no user, create an internal anonymous user
    if not utilisateur:
        utilisateur = Utilisateur(
            id=generate_uuid(),
            nom='Anonymous',
            prenom='Internal User',
            email=f'anonymous-internal-{generate_uuid()}@pnhg.local',
            profil='collaborateur interne',
            actif=True
        )
        db.session.add(utilisateur)
        db.session.commit()
        log_audit('utilisateur', utilisateur.id, 'CREATE', utilisateur.id, None, {
            'nom': utilisateur.nom,
            'prenom': utilisateur.prenom,
            'email': utilisateur.email,
            'profil': utilisateur.profil
        })

    # Get or create session
    session_chat = None
    if session_id:
        session_chat = SessionChat.query.filter_by(id=session_id, user_id=utilisateur.id).first()
    if not session_chat:
        session_chat = SessionChat(
            id=generate_uuid(),
            user_id=utilisateur.id,
            chatbot='B',
            canal=request.headers.get('User-Agent', 'internal')
        )
        db.session.add(session_chat)
        db.session.commit()
        log_audit('session_chat', session_chat.id, 'CREATE', utilisateur.id, None, {
            'user_id': utilisateur.id,
            'chatbot': session_chat.chatbot,
            'canal': session_chat.canal
        })

    # Save user message
    user_message = Message(
        id=generate_uuid(),
        session_id=session_chat.id,
        role='user',
        contenu_texte=message_text
    )
    db.session.add(user_message)
    db.session.commit()
    log_audit('message', user_message.id, 'CREATE', utilisateur.id, None, {
        'session_id': session_chat.id,
        'role': user_message.role,
        'contenu_texte': user_message.contenu_texte[:100]
    })

    # Update session message count
    session_chat.nb_messages += 1
    db.session.commit()

    # Process with RAG pipeline (similar to Chatbot A but with IT focus)
    start_time = datetime.utcnow()

    # Search for relevant chunks in the IT knowledge base
    # We'll use the same Weaviate instance but could filter by a different tenant or tag
    # For Phase 1, we'll use the same search but note that the corpus should include IT documentation
    tenant = "it_internal"  # Different tenant for IT knowledge base
    chunks = rag_service.search_similar_chunks(message_text, tenant=tenant, limit=5)

    # Calculate confidence score
    confidence_score = rag_service.calculate_confidence_score(chunks)

    # Generate response (adapted for IT support)
    response_text = rag_service.generate_response(message_text, chunks, stream=False)

    end_time = datetime.utcnow()
    duration_ms = int((end_time - start_time).total_seconds() * 1000)

    # Save assistant message
    assistant_message = Message(
        id=generate_uuid(),
        session_id=session_chat.id,
        role='assistant',
        contenu_texte=response_text,
        score_confiance=confidence_score,
        nb_chunks=len(chunks),
        duree_ms=duration_ms
    )
    db.session.add(assistant_message)
    db.session.commit()
    log_audit('message', assistant_message.id, 'CREATE', utilisateur.id, None, {
        'session_id': session_chat.id,
        'role': assistant_message.role,
        'score_confiance': assistant_message.score_confiance,
        'duree_ms': assistant_message.duree_ms
    })

    # Update session message count
    session_chat.nb_messages += 1
    session_chat.horodatage_fin = datetime.utcnow()
    db.session.commit()

    # For Chatbot B, we also need to create a ticket if the issue is not resolved
    # For simplicity, we'll create a ticket for every message in Chatbot B
    # In a real system, we might have logic to determine if a ticket is needed
    ticket = TicketIncident(
        id=generate_uuid(),
        user_id=utilisateur.id,
        categorie="LOGICIEL",  # Default, could be determined from message content
        priorite="P2",         # Default
        description=message_text,
        statut="ouvert"
    )
    db.session.add(ticket)
    db.session.commit()
    log_audit('ticket_incident', ticket.id, 'CREATE', utilisateur.id, None, {
        'user_id': utilisateur.id,
        'categorie': ticket.categorie,
        'priorite': ticket.priorite,
        'description': ticket.description[:100]
    })

    # Prepare response
    response = {
        "session_id": session_chat.id,
        "ticket_id": ticket.id,
        "message": response_text,
        "confidence_score": confidence_score,
        "timestamp": assistant_message.horodatage.isoformat()
    }

    return jsonify(response), 200

# Health check endpoint (already in app.py, but we can have another here if needed)
@bp.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy"}), 200

# Endpoint to get chat history
@bp.route('/session/<session_id>/messages', methods=['GET'])
def get_session_messages(session_id):
    """Get all messages for a given session."""
    messages = Message.query.filter_by(session_id=session_id).order_by(Message.horodatage.asc()).all()
    result = []
    for msg in messages:
        result.append({
            "id": msg.id,
            "role": msg.role,
            "contenu": msg.contenu_texte,
            "horodatage": msg.horodatage.isoformat(),
            "score_confiance": msg.score_confiance,
            "nb_chunks": msg.nb_chunks,
            "duree_ms": msg.duree_ms
        })
    return jsonify(result), 200

# Endpoint to escalate a session (for Chatbot A)
@bp.route('/session/<session_id>/escalate', methods=['POST'])
def escalate_session(session_id):
    """Manually escalate a session to human agent."""
    data = request.get_json() or {}
    motif = data.get('motif', 'Manual escalation')
    agent_assign = data.get('agent_assign', '')

    session_chat = SessionChat.query.filter_by(id=session_id).first()
    if not session_chat:
        return jsonify({"error": "Session not found"}), 404

    # Check if escalation already exists
    existing_escalation = Escalade.query.filter_by(session_id=session_id).first()
    if existing_escalation:
        return jsonify({"error": "Escalation already exists for this session"}), 400

    escalation = Escalade(
        id=generate_uuid(),
        session_id=session_id,
        motif=motif,
        agent_assign=agent_assign,
        statut="ouvert"
    )
    db.session.add(escalation)
    db.session.commit()
    log_audit('escalade', escalation.id, 'CREATE', flask_session.get('user_id'), None, {
        'session_id': session_id,
        'motif': motif,
        'agent_assign': agent_assign
    })

    return jsonify({
        "escalation_id": escalation.id,
        "message": "Session escalated successfully"
    }), 200
