import os

from flask import Flask

from . import db
from .routes import bp as main_bp


def create_app(test_config=None):
    """Cria e configura a aplicação Flask (app factory)."""
    app = Flask(__name__, instance_relative_config=True)

    # SECRET_KEY: em produção, definir a variável de ambiente SECRET_KEY.
    # O fallback abaixo é APENAS para desenvolvimento local e não deve ser
    # usado em produção.
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-key-nao-usar-em-producao"),
        DATABASE=os.path.join(app.instance_path, "estoque.db"),
    )

    if test_config is not None:
        app.config.update(test_config)

    # Garante que a pasta instance/ exista (onde o banco SQLite fica).
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    app.register_blueprint(main_bp)

    # Garante que as tabelas existam (idempotente; ver app/schema.sql).
    with app.app_context():
        db.init_db()

    return app
