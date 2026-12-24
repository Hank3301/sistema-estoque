import os

from tests.helpers import delete_json, post_json, put_json


# ---------------------------------------------------------------------------
# Isolamento do banco de teste
# ---------------------------------------------------------------------------


def test_usa_banco_temporario_isolado(app):
    """Garante que os testes não apontam para instance/estoque.db."""
    db_path = os.path.normcase(app.config["DATABASE"])
    instance_db = os.path.normcase(os.path.join(app.instance_path, "estoque.db"))
    assert db_path != instance_db
    assert os.path.basename(db_path) == "teste.db"


# ---------------------------------------------------------------------------
# CSRF obrigatório em mutações (representativo por tipo)
# ---------------------------------------------------------------------------


def _criar_produto(client, csrf_token, **overrides):
    dados = {
        "nome": "Produto CSRF",
        "sku": "CSRF-001",
        "categoria": "Teste",
        "qtd": 5,
        "minimo": 1,
    }
    dados.update(overrides)
    resp = post_json(client, "/api/produtos", dados, csrf_token)
    assert resp.status_code == 201
    return resp.get_json()["produto"]


def test_csrf_obrigatorio_no_cadastro(client, csrf_token):
    resp = client.post(
        "/api/produtos",
        json={"nome": "X", "sku": "X-1", "categoria": "C", "qtd": 1, "minimo": 0},
    )
    assert resp.status_code == 403
    body = resp.get_json()
    assert body["ok"] is False
    assert "csrf" in body["erro"].lower()

    # Mutação não aconteceu
    assert client.get("/api/produtos").get_json()["produtos"] == []


def test_csrf_obrigatorio_na_edicao(client, csrf_token):
    produto = _criar_produto(client, csrf_token)

    resp = client.put(
        f"/api/produtos/{produto['id']}",
        json={"nome": "Alterado", "sku": "CSRF-001", "categoria": "Teste", "qtd": 9, "minimo": 1},
    )
    assert resp.status_code == 403
    assert resp.get_json()["ok"] is False

    # Estado original preservado
    atual = client.get("/api/produtos").get_json()["produtos"][0]
    assert atual["nome"] == "Produto CSRF"
    assert atual["qtd"] == 5


def test_csrf_obrigatorio_na_exclusao(client, csrf_token):
    produto = _criar_produto(client, csrf_token)

    resp = client.delete(f"/api/produtos/{produto['id']}")
    assert resp.status_code == 403
    assert resp.get_json()["ok"] is False

    # Produto continua existindo
    produtos = client.get("/api/produtos").get_json()["produtos"]
    assert len(produtos) == 1
    assert produtos[0]["id"] == produto["id"]


def test_csrf_obrigatorio_na_movimentacao(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=5)

    resp = client.post(
        f"/api/produtos/{produto['id']}/movimentacoes",
        json={"tipo": "entrada", "quantidade": 1},
    )
    assert resp.status_code == 403
    assert resp.get_json()["ok"] is False

    # Saldo e histórico intactos
    atual = client.get("/api/produtos").get_json()["produtos"][0]
    assert atual["qtd"] == 5
    movs = client.get(f"/api/produtos/{produto['id']}/movimentacoes").get_json()["movimentacoes"]
    assert movs == []


def test_csrf_invalido_e_rejeitado(client, csrf_token):
    # Token errado (sessão existe, token não confere)
    resp = client.post(
        "/api/produtos",
        json={"nome": "X", "sku": "X-1", "categoria": "C", "qtd": 1, "minimo": 0},
        headers={"X-CSRF-Token": "token-invalido"},
    )
    assert resp.status_code == 403
    assert resp.get_json()["ok"] is False


# ---------------------------------------------------------------------------
# Situação de estoque (regra de produto)
# ---------------------------------------------------------------------------
# A regra é aplicada no front-end (app/static/app.js: situacao()).
# Estes testes validam a regra canônica contra os dados reais retornados pela
# API, garantindo que o contrato de dados (qtd/minimo) suporta a classificação.


def situacao(qtd, minimo):
    """Regra canônica (espelha PRODUTO.md / app/static/app.js)."""
    if qtd == 0:
        return "Sem estoque"
    if qtd <= minimo:
        return "Estoque baixo"
    return "Em dia"


def test_regra_situacao_casos_canonicos():
    assert situacao(qtd=0, minimo=5) == "Sem estoque"
    assert situacao(qtd=3, minimo=5) == "Estoque baixo"
    assert situacao(qtd=10, minimo=5) == "Em dia"
    # Bordas
    assert situacao(qtd=5, minimo=5) == "Estoque baixo"  # qtd == mínimo
    assert situacao(qtd=0, minimo=0) == "Sem estoque"    # qtd 0 tem precedência


def test_situacao_reflete_dados_reais_da_api(client, csrf_token):
    sem_estoque = _criar_produto(client, csrf_token, nome="Sem", sku="SIT-000", qtd=0, minimo=5)
    baixo = _criar_produto(client, csrf_token, nome="Baixo", sku="SIT-LOW", qtd=3, minimo=5)
    em_dia = _criar_produto(client, csrf_token, nome="Em dia", sku="SIT-OK", qtd=10, minimo=5)
    no_limite = _criar_produto(client, csrf_token, nome="Limite", sku="SIT-LIM", qtd=5, minimo=5)

    resp = client.get("/api/produtos")
    produtos = {p["id"]: p for p in resp.get_json()["produtos"]}

    assert situacao(produtos[sem_estoque["id"]]["qtd"], produtos[sem_estoque["id"]]["minimo"]) == "Sem estoque"
    assert situacao(produtos[baixo["id"]]["qtd"], produtos[baixo["id"]]["minimo"]) == "Estoque baixo"
    assert situacao(produtos[em_dia["id"]]["qtd"], produtos[em_dia["id"]]["minimo"]) == "Em dia"
    assert situacao(produtos[no_limite["id"]]["qtd"], produtos[no_limite["id"]]["minimo"]) == "Estoque baixo"


def test_situacao_muda_apos_movimentacao(client, csrf_token):
    produto = _criar_produto(client, csrf_token, nome="Movel", sku="SIT-MOV", qtd=2, minimo=2)
    pid = produto["id"]
    assert situacao(produto["qtd"], produto["minimo"]) == "Estoque baixo"

    # Saída zera -> Sem estoque
    resp = post_json(client, f"/api/produtos/{pid}/movimentacoes", {"tipo": "saida", "quantidade": 2}, csrf_token)
    p = resp.get_json()["produto"]
    assert situacao(p["qtd"], p["minimo"]) == "Sem estoque"

    # Entrada acima do mínimo -> Em dia
    resp = post_json(client, f"/api/produtos/{pid}/movimentacoes", {"tipo": "entrada", "quantidade": 5}, csrf_token)
    p = resp.get_json()["produto"]
    assert situacao(p["qtd"], p["minimo"]) == "Em dia"
