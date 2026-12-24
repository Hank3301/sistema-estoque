import re

import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    """Cria app com banco SQLite temporário (isolado por teste)."""
    db_path = tmp_path / "teste.db"
    app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(db_path),
            "SECRET_KEY": "test-secret-nao-usar-em-producao",
        }
    )
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def csrf_token(client):
    """Obtém token CSRF da página inicial (e estabelece sessão)."""
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    match = re.search(r'name="csrf-token" content="([^"]+)"', html)
    assert match, "Token CSRF não encontrado no HTML da página inicial."
    return match.group(1)
