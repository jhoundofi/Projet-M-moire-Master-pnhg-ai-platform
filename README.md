# PNHG AI Platform

Plateforme IA souveraine pour PNHG Filiale Bénin, conçue pour améliorer la communication externe et le support informatique interne.

## Architecture

La plateforme se compose de plusieurs services orchestrés par Docker Compose :

- **nginx** : Reverse proxy et serveur de fichiers statiques pour les frontend
- **chatbot-a** : Application Flask pour le chatbot externe (présentation)
- **chatbot-b** : Application Flask pour le chatbot interne (assistance IT)
- **ollama** : Modèle de langage LLaMA 3.2 pour la génération de texte
- **weaviate** : Base de données vectorielle pour le stockage des embeddings
- **transformers** : Service d'embedding pour la vectorisation du texte
- **postgres** : Base de données relationnelle pour les données structurées
- **redis** : Cache et stockage de sessions
- **phoenix** : Observabilité des appels LLM/RAG
- **prometheus** : Système de monitoring et d'alerting
- **grafana** : Plateforme de visualisation des métriques

## Démarrage rapide

### Prérequis

- Docker et Docker Compose installés
- Au moins 4 Go de RAM disponibles (plus si possible pour les modèles LLM)

### Étapes

1. Cloner le dépôt :
   ```bash
   git clone <repository-url>
   cd pnhg-ai-platform
   ```

2. Construire et démarrer les services :
   ```bash
   docker-compose up --build
   ```

3. Attendre que tous les services soient prêts (cela peut prendre plusieurs minutes au premier démarrage pour le téléchargement des modèles).

4. Accéder aux interfaces :
   - Chatbot A (externe) : https://localhost/chatbot-a/
   - Chatbot B (interne) : https://localhost/chatbot-b/
   - Prometheus : http://localhost:9090
   - Grafana : http://localhost:3000 (identifiant : admin, mot de passe : admin)
   - API documentation : https://localhost/api/ (à étendre)

### Variables d'environnement

Les variables d'environnement sont définies dans le fichier `docker-compose.yml` et peuvent être ajustées selon les besoins.

Un fichier `.env.example` est disponible dans le répertoire `backend/` pour le développement local hors Docker.

## Développement

### Backend

Le backend est une application Flask située dans le répertoire `backend/`.

Pour exécuter le backend en mode développement :
```bash
cd backend
pip install -r requirements.txt
flask run
```

### Frontend

Les fichiers frontend sont situés dans les répertoires `frontend/chatbot-a/` et `frontend/chatbot-b/` et sont servis directement par nginx.

## API

### Chatbot A (Externe)
- `POST /api/chatbot-a/message` : Envoyer un message au chatbot externe

### Chatbot B (Interne)
- `POST /api/chatbot-b/message` : Envoyer un message au chatbot interne

### Santé
- `GET /api/health` : Vérifier l'état de l'application

## Données

Le modèle de données est défini dans `backend/models/models.py` et inclut :
- Utilisateur
- Session de chat
- Message
- Document et Chunk (pour le RAG)
- Ticket d'incident
- Escalade
- Journal d'audit

## Observabilité

La plateforme intègre plusieurs solutions d'observabilité :
- **Phoenix (Arize)** : Pour la traçabilité détaillée des appels LLM/RAG. Disponible à l'adresse : http://localhost:6006
- **Prometheus + Grafana** : Pour le monitoring des métriques système et applicatives. Prometheus disponible à http://localhost:9090 et Grafana à http://localhost:3000

## Licence

Propriétaire - PNHG Filiale Bénin