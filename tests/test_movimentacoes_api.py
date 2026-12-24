from tests.helpers import delete_json, post_json


def _criar_produto(client, csrf_token, **overrides):
    dados = {
        "nome": "Caneta Azul",
        "sku": "CAN-001",
        "categoria": "Papelaria",
        "qtd": 5,
        "minimo": 2,
    }
    dados.update(overrides)
    resp = post_json(client, "/api/produtos", dados, csrf_token)
    assert resp.status_code == 201
    return resp.get_json()["produto"]


# --- Entrada / saída / saldo ---


def test_entrada_aumenta_quantidade_e_registra_historico(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=5)

    resp = post_json(
        client,
        f"/api/produtos/{produto['id']}/movimentacoes",
        {"tipo": "entrada", "quantidade": 3},
        csrf_token,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert body["produto"]["qtd"] == 8

    # Histórico geral contém o registro
    resp = client.get("/api/movimentacoes")
    assert resp.status_code == 200
    movs = resp.get_json()["movimentacoes"]
    assert len(movs) == 1
    m = movs[0]
    assert m["produto_id"] == produto["id"]
    assert m["produto_nome"] == "Caneta Azul"
    assert m["produto_sku"] == "CAN-001"
    assert m["tipo"] == "entrada"
    assert m["quantidade"] == 3
    assert m["saldo_resultante"] == 8
    assert isinstance(m["criado_em"], str) and len(m["criado_em"]) >= 16


def test_saida_diminui_quantidade_e_registra_historico(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=5)

    resp = post_json(
        client,
        f"/api/produtos/{produto['id']}/movimentacoes",
        {"tipo": "saida", "quantidade": 2},
        csrf_token,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert body["produto"]["qtd"] == 3

    resp = client.get(f"/api/produtos/{produto['id']}/movimentacoes")
    assert resp.status_code == 200
    movs = resp.get_json()["movimentacoes"]
    assert len(movs) == 1
    assert movs[0]["tipo"] == "saida"
    assert movs[0]["quantidade"] == 2
    assert movs[0]["saldo_resultante"] == 3


def test_saida_maior_que_saldo_e_bloqueada_e_nao_altera_estado(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=5)
    produto_id = produto["id"]

    resp = post_json(
        client,
        f"/api/produtos/{produto_id}/movimentacoes",
        {"tipo": "saida", "quantidade": 6},
        csrf_token,
    )
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["ok"] is False
    assert "insuficiente" in body["erro"].lower()
    assert "5" in body["erro"]  # saldo disponível informado

    # Saldo permanece igual
    resp = client.get("/api/produtos")
    produto_atual = [p for p in resp.get_json()["produtos"] if p["id"] == produto_id][0]
    assert produto_atual["qtd"] == 5

    # Nenhum registro de movimentação foi criado
    resp = client.get(f"/api/produtos/{produto_id}/movimentacoes")
    assert resp.get_json()["movimentacoes"] == []


def test_saida_igual_ao_saldo_zera_estoque(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=4)

    resp = post_json(
        client,
        f"/api/produtos/{produto['id']}/movimentacoes",
        {"tipo": "saida", "quantidade": 4},
        csrf_token,
    )
    assert resp.status_code == 200
    assert resp.get_json()["produto"]["qtd"] == 0

    # Saída com saldo zerado deve ser bloqueada
    resp = post_json(
        client,
        f"/api/produtos/{produto['id']}/movimentacoes",
        {"tipo": "saida", "quantidade": 1},
        csrf_token,
    )
    assert resp.status_code == 400
    assert "insuficiente" in resp.get_json()["erro"].lower()


# --- Histórico (geral e por produto) ---


def test_historico_geral_e_por_produto(client, csrf_token):
    p1 = _criar_produto(client, csrf_token, nome="Produto A", sku="AAA-001", qtd=10)
    p2 = _criar_produto(client, csrf_token, nome="Produto B", sku="BBB-001", qtd=10)

    post_json(client, f"/api/produtos/{p1['id']}/movimentacoes", {"tipo": "entrada", "quantidade": 2}, csrf_token)
    post_json(client, f"/api/produtos/{p2['id']}/movimentacoes", {"tipo": "saida", "quantidade": 1}, csrf_token)
    post_json(client, f"/api/produtos/{p1['id']}/movimentacoes", {"tipo": "saida", "quantidade": 3}, csrf_token)

    # Geral: 3 registros
    resp = client.get("/api/movimentacoes")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    movs = body["movimentacoes"]
    assert len(movs) == 3
    # Ordem: mais recente primeiro
    assert [m["produto_id"] for m in movs] == [p1["id"], p2["id"], p1["id"]]

    # Por produto (endpoint dedicado)
    resp = client.get(f"/api/produtos/{p1['id']}/movimentacoes")
    assert resp.status_code == 200
    movs_p1 = resp.get_json()["movimentacoes"]
    assert len(movs_p1) == 2
    assert all(m["produto_id"] == p1["id"] for m in movs_p1)

    # Por produto (query string)
    resp = client.get(f"/api/movimentacoes?produto_id={p2['id']}")
    assert resp.status_code == 200
    movs_p2 = resp.get_json()["movimentacoes"]
    assert len(movs_p2) == 1
    assert movs_p2[0]["produto_id"] == p2["id"]
    assert movs_p2[0]["produto_nome"] == "Produto B"


def test_historico_de_produto_inexistente_retorna_404(client, csrf_token):
    resp = client.get("/api/produtos/99999/movimentacoes")
    assert resp.status_code == 404
    assert resp.get_json()["ok"] is False


# --- Validação da movimentação ---


def test_movimentacao_payload_invalido(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=10)
    url = f"/api/produtos/{produto['id']}/movimentacoes"

    # tipo inválido
    resp = post_json(client, url, {"tipo": "ajuste", "quantidade": 1}, csrf_token)
    assert resp.status_code == 400
    assert resp.get_json()["ok"] is False

    # quantidade zero
    resp = post_json(client, url, {"tipo": "entrada", "quantidade": 0}, csrf_token)
    assert resp.status_code == 400

    # quantidade negativa
    resp = post_json(client, url, {"tipo": "entrada", "quantidade": -1}, csrf_token)
    assert resp.status_code == 400

    # quantidade decimal
    resp = post_json(client, url, {"tipo": "entrada", "quantidade": 1.2}, csrf_token)
    assert resp.status_code == 400

    # corpo inválido / ausente
    resp = client.post(url, headers={"X-CSRF-Token": csrf_token})
    assert resp.status_code == 400

    # produto não existe
    resp = post_json(client, "/api/produtos/99999/movimentacoes", {"tipo": "entrada", "quantidade": 1}, csrf_token)
    assert resp.status_code == 404


def test_movimentacao_rejeita_quantidade_bool(client, csrf_token):
    produto = _criar_produto(client, csrf_token, qtd=10)
    resp = post_json(
        client,
        f"/api/produtos/{produto['id']}/movimentacoes",
        {"tipo": "entrada", "quantidade": True},
        csrf_token,
    )
    assert resp.status_code == 400
    assert resp.get_json()["ok"] is False
