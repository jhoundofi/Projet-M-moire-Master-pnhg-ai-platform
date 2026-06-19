#!/usr/bin/env python3
"""
Main entry point for the PNHG AI Platform Flask application.
"""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import redis
from prometheus_flask_exporter import PrometheusMetrics
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def create_app():
    app = Flask(__name__)

    # Configuration
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv(
        'DATABASE_URL',
        'postgresql://pnhg:pnhg_password@postgres:5432/pnhg'
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)

    # Initialize Prometheus metrics
    metrics = PrometheusMetrics(app, group_by='endpoint')

    # Redis connection
    redis_client = redis.from_url(os.getenv('REDIS_URL', 'redis://redis:6379/0'))
    app.redis_client = redis_client

    # Register blueprints
    from api.routes import bp as api_bp
    app.register_blueprint(api_bp, url_prefix='/api')

    # Health check endpoint
    @app.route('/health')
    def health():
        return {'status': 'healthy'}, 200

    return app

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=os.getenv('FLASK_DEBUG', 'false').lower() == 'true')