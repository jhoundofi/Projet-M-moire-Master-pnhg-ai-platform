# Résumé de la configuration du monitoring pour PNHG AI Platform

## Composants ajoutés

### 1. Services Docker Compose
- **Prometheus** : Système de collecte et de stockage des métriques
- **Grafana** : Plateforme de visualisation et d'alerting

### 2. Configuration
- **Prometheus** (`docker/prometheus/prometheus.yml`) :
  - Configuration de base avec intervalles de scrape de 15s
  - Cibles configurées : 
    - Prometheus lui-même
    - Applications Flask (chatbot-a et chatbot-b)
    - Redis
    - Weaviate
- **Grafana** :
  - Provisioning des datasources (Prometheus par défaut)
  - Provisioning des dashboards avec un tableau de bord préliminaire
  - Identifiants par défaut : admin/admin

### 3. Intégration application
- Ajout de `prometheus-flask-exporter==0.22.2` à requirements.txt
- Initialisation des métriques Prometheus dans `app.py` :
  ```python
  metrics = PrometheusMetrics(app, group_by='endpoint')
  ```
- Exposition automatique des métriques standards Flask à l'endpoint `/metrics`

## Métriques exposées

Par défaut, prometheus-flask-exporter expose :
- `http_requests_total` : Compteur de requêtes HTTP
- `http_request_duration_seconds` : Histogramme de la durée des requêtes
- `flask_http_request_total` : Compteur spécifique à Flask
- `flask_http_request_duration_seconds` : Histogramme spécifique à Flask
- Métriques processus Python (mémoire, CPU, etc.)

## Accès aux interfaces

Après déploiement avec `docker-compose up --build` :
- **Prometheus** : http://localhost:9090
  - Interface de requête : http://localhost:9090/graph
  - État des cibles : http://localhost:9090/targets
- **Grafana** : http://localhost:3000
  - Connexion : admin / admin
  - Dashboard préconfiguré : "PNHG AI Platform Overview"
- **Phoenix** (déjà existant) : http://localhost:6006

## Dashboard Grafana préconfiguré

Le dashboard inclut :
1. Taux de requêtes des applications Flask
2. Statut Weaviate (indicateur up/down)
3. Statut Redis (indicateur up/down)
4. Durée des requêtes
5. Utilisation mémoire des processus

## Prochaines étapes recommandées

1. **Personnaliser les métriques applicatives** :
   - Ajouter des compteurs personnalisés pour les requêtes RAG
   - Mesurer les scores de confiance et les taux d'escalade
   - Suivre les latences des différents composants (Weaviate, Ollama, etc.)

2. **Configurer des alertes** :
   - Seuil de latence élevé (> 3s pour Chatbot A/B)
   - Taux d'erreur HTTP > 1%
   - Services indisponibles (cible down dans Prometheus)
   - Utilisation mémoire critique

3. **Enrichir le dashboard Grafana** :
   - Graphiques spécifiques au RAG (taux de confiance, nombre de chunks)
   - Métriques métier (nombre de sessions, tickets créés, etc.)
   - Vue par tenant/projet pour la multi-tennance Weaviate

4. **Intégrer les logs** :
   - Configurer Loki ou Elasticsearch pour l'agrégation des logs
   - Connecter Grafana au système de logs pour le corrélation métriques/logs

## Dépendances

Les nouveaux services nécessitent :
- Prometheus : ~50 MB RAM au démarrage, évolue avec la rétention
- Grafana : ~100 MB RAM au démarwood
- Aucune modification matérielle significative requise pour la Phase 1

## Sécurité

Dans un environnement de production :
- Modifier les identifiants par défaut de Grafana
- Limiter l'accès externe aux interfaces de monitoring
- Activer l'authentification pour Prometheus si exposé en externe
- Utiliser des secrets Docker pour les mots de passe plutôt que des variables d'environnement en clair