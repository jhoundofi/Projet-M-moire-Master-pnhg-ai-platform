-- PostgreSQL schema for PNHG AI Platform
-- Based on section 7 of the specification

-- Drop tables if they exist (for clean initialization)
DROP TABLE IF EXISTS AUDIT_LOG CASCADE;
DROP TABLE IF EXISTS ESCALADE CASCADE;
DROP TABLE IF EXISTS TICKET_INCIDENT CASCADE;
DROP TABLE IF EXISTS CHUNK CASCADE;
DROP TABLE IF EXISTS DOCUMENT CASCADE;
DROP TABLE IF EXISTS MESSAGE CASCADE;
DROP TABLE IF EXISTS SESSION_CHAT CASCADE;
DROP TABLE IF EXISTS UTILISATEUR CASCADE;

-- Create tables

-- UTILISATEUR table
CREATE TABLE UTILISATEUR (
    id UUID PRIMARY KEY,
    nom VARCHAR(255) NOT NULL,
    prenom VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    profil VARCHAR(50) NOT NULL, -- acheteur, investisseur, partenaire institutionnel, collaborateur interne
    département VARCHAR(100),
    poste VARCHAR(100),
    profil_technique VARCHAR(20), -- DEBUTANT, INTERMEDIAIRE, AVANCE
    date_création TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actif BOOLEAN NOT NULL DEFAULT TRUE
);

-- SESSION_CHAT table
CREATE TABLE SESSION_CHAT (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    chatbot VARCHAR(1) NOT NULL CHECK (chatbot IN ('A', 'B')),
    démarrage TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fin TIMESTAMP,
    nb_messages INTEGER NOT NULL DEFAULT 0,
    canal VARCHAR(50),
    FOREIGN KEY (user_id) REFERENCES UTILISATEUR(id)
);

-- MESSAGE table
CREATE TABLE MESSAGE (
    id UUID PRIMARY KEY,
    session_id UUID NOT NULL,
    role VARCHAR(10) NOT NULL CHECK (role IN ('user', 'assistant')),
    contenu_texte TEXT NOT NULL,
    horodatage TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    score_confiance FLOAT,
    nb_chunks INTEGER,
    durée_ms INTEGER,
    FOREIGN KEY (session_id) REFERENCES SESSION_CHAT(id)
);

-- DOCUMENT table
CREATE TABLE DOCUMENT (
    id UUID PRIMARY KEY,
    titre VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    source_path TEXT,
    date_création DATE,
    date_maj DATE,
    niveau_confidentialité VARCHAR(20), -- public, interne, confidentiel, secret
    nb_chunks INTEGER NOT NULL DEFAULT 0,
    statut_indexation VARCHAR(20) NOT NULL DEFAULT 'en_attente', -- en_attente, indexé, échec
    FOREIGN KEY (id) REFERENCES CHUNK(document_id) -- This will be created properly below
);

-- CHUNK table
CREATE TABLE CHUNK (
    id UUID PRIMARY KEY,
    document_id UUID NOT NULL,
    contenu_texte TEXT NOT NULL,
    weaviate_vector_id UUID,
    position_dans_doc INTEGER,
    nb_tokens INTEGER,
    métadonnées_json JSONB,
    FOREIGN KEY (document_id) REFERENCES DOCUMENT(id)
);

-- TICKET_INCIDENT table
CREATE TABLE TICKET_INCIDENT (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    catégorie VARCHAR(50) NOT NULL, -- LOGICIEL, MATERIEL, RESEAU, ACCES/COMPTE, AUTRE
    priorité VARCHAR(10) NOT NULL CHECK (priorité IN ('P1', 'P2', 'P3')),
    description TEXT NOT NULL,
    statut VARCHAR(20) NOT NULL DEFAULT 'ouvert', -- ouvert, en_cours, résolu, fermé
    technicien_id UUID,
    résolution TEXT,
    créé_à TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    résolu_à TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES UTILISATEUR(id),
    FOREIGN KEY (technicien_id) REFERENCES UTILISATEUR(id)
);

-- ESCALADE table
CREATE TABLE ESCALADE (
    id UUID PRIMARY KEY,
    session_id UUID NOT NULL,
    motif TEXT NOT NULL,
    agent_assigné UUID,
    statut VARCHAR(20) NOT NULL DEFAULT 'ouvert', -- ouvert, en_cours, résolu
    créé_à TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    résolu_à TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES SESSION_CHAT(id),
    FOREIGN KEY (agent_assigné) REFERENCES UTILISATEUR(id)
);

-- AUDIT_LOG table
CREATE TABLE AUDIT_LOG (
    id UUID PRIMARY KEY,
    entité VARCHAR(50) NOT NULL,
    entité_id UUID NOT NULL,
    action VARCHAR(50) NOT NULL,
    acteur UUID NOT NULL,
    horodatage TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ip_source INET,
    données_avant JSONB,
    données_après JSONB,
    FOREIGN KEY (acteur) REFERENCES UTILISATEUR(id)
);

-- Indexes for performance
CREATE INDEX idx_session_chat_user_id ON SESSION_CHAT(user_id);
CREATE INDEX idx_session_chat_chatbot ON SESSION_CHAT(chatbot);
CREATE INDEX idx_message_session_id ON MESSAGE(session_id);
CREATE INDEX idx_message_horodatage ON MESSAGE(horodatage);
CREATE INDEX idx_document_niveau_confidentialité ON DOCUMENT(niveau_confidentialité);
CREATE INDEX idx_chunk_document_id ON CHUNK(document_id);
CREATE INDEX idx_ticket_incident_user_id ON TICKET_INCIDENT(user_id);
CREATE INDEX idx_ticket_incident_statut ON TICKET_INCIDENT(statut);
CREATE INDEX idx_ticket_incident_priorité ON TICKET_INCIDENT(priorité);
CREATE INDEX idx_escalade_session_id ON ESCALADE(session_id);
CREATE INDEX idx_audit_log_entité ON AUDIT_LOG(entité);
CREATE INDEX idx_audit_log_acteur ON AUDIT_LOG(acteur);
CREATE INDEX idx_audit_log_horodatage ON AUDIT_LOG(horodatage);

-- Insert some sample data for testing
INSERT INTO UTILISATEUR (id, nom, prenom, email, profil, département, poste, profil_technique, actif) VALUES
('11111111-1111-1111-1111-111111111111', 'Dupont', 'Jean', 'jean.dupont@pnhg.bj', 'collaborateur interne', 'IT', 'Administrateur Système', 'AVANCE', TRUE),
('22222222-2222-2222-2222-222222222222', 'Martin', 'Marie', 'marie.martin@pnhg.bj', 'collaborateur interne', 'Comptabilité', 'Comptable', 'DEBUTANT', TRUE),
('33333333-3333-3333-3333-333333333333', 'Adebayo', 'Kofi', 'kofi.adebayo@email.com', 'acheteur', NULL, NULL, NULL, TRUE),
('44444444-4444-4444-4444-444444444444', 'Investor', 'Foreign', 'foreign.investor@email.com', 'investisseur', NULL, NULL, NULL, TRUE);

-- Create a sample session and message for testing
INSERT INTO SESSION_CHAT (id, user_id, chatbot, démarrage, nb_messages) VALUES
('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', '11111111-1111-1111-1111-111111111111', 'A', CURRENT_TIMESTAMP, 0);

INSERT INTO MESSAGE (id, session_id, role, contenu_texte, horodatage, score_confiance, nb_chunks, durée_ms) VALUES
('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaab', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'assistant', 'Bonjour! Je suis l''assistant du projet PNHG. Comment puis-je vous aider aujourd''hui?', CURRENT_TIMESTAMP, 0.95, 0, 100);
