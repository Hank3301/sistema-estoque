from tests.helpers import delete_json, post_json, put_json


def _payload(**overrides):
    dados = {
        "nome": "Caneta Azul",
        "sku": "CAN-001",
        "categoria": "Papelaria",
        "qtd": 10,
        "minimo": 2,
    }
    dados.update(overrides)
    return dados


def _criar_produto(client, csrf_token, **overrides):
    resp = post_json(client, "/api/produtos", _payload(**overrides), csrf_token)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["ok"] is True
    return body["produto"]


# --- CRUD ---


def test_criar_listar_editar_excluir_produto(client, csrf_token):
    # Criar
    resp = post_json(client, "/api/produtos", _payload(), csrf_token)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["ok"] is True
    produto = body["produto"]
    assert produto["nome"] == "Caneta Azul"
    assert produto["sku"] == "CAN-001"
    assert produto["categoria"] == "Papelaria"
    assert produto["qtd"] == 10
    assert produto["minimo"] == 2
    assert isinstance(produto["id"], int)
    produto_id = produto["id"]

    # Listar
    resp = client.get("/api/produtos")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert len(body["produtos"]) == 1
    assert body["produtos"][0]["id"] == produto_id

    # Editar
    resp = put_json(
        client,
        f"/api/produtos/{produto_id}",
        _payload(nome="Caneta Preta", sku="CAN-002", qtd=7, minimo=3),
        csrf_token,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert body["produto"]["nome"] == "Caneta Preta"
    assert body["produto"]["sku"] == "CAN-002"
    assert body["produto"]["qtd"] == 7
    assert body["produto"]["minimo"] == 3

    # Excluir
    resp = delete_json(client, f"/api/produtos/{produto_id}", csrf_token)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert body["produtos"] == []

    # Confirma que não existe mais
    resp = client.get("/api/produtos")
    assert resp.get_json()["produtos"] == []


def test_listagem_inicial_vazia(client):
    resp = client.get("/api/produtos")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert body["produtos"] == []


# --- SKU único case-insensitive ---


def test_sku_unico_case_insensitive_no_cadastro(client, csrf_token):
    _criar_produto(client, csrf_token, sku="ABC-123")

    resp = post_json(client, "/api/produtos", _payload(nome="Outro", sku="abc-123"), csrf_token)
    assert resp.status_code == 409
    body = resp.get_json()
    assert body["ok"] is False
    assert "sku" in body["erro"].lower() or "código" in body["erro"].lower()
    assert "já existe" in body["erro"].lower()


def test_sku_unico_case_insensitive_na_edicao(client, csrf_token):
    p1 = _criar_produto(client, csrf_token, nome="Produto A", sku="AAA-001")
    p2 = _criar_produto(client, csrf_token, nome="Produto B", sku="BBB-001")

    # Tenta alterar p2 para colidir com p1 (case-insensitive)
    resp = put_json(
        client,
        f"/api/produtos/{p2['id']}",
        _payload(nome="Produto B", sku="aaa-001"),
        csrf_token,
    )
    assert resp.status_code == 409
    body = resp.get_json()
    assert body["ok"] is False
    assert "já existe" in body["erro"].lower()

    # Garante que p2 não foi alterado
    resp = client.get("/api/produtos")
    produtos = {p["id"]: p for p in resp.get_json()["produtos"]}
    assert produtos[p2["id"]]["sku"] == "BBB-001"


def test_edicao_mesmo_produto_pode_manter_sku(client, csrf_token):
    produto = _criar_produto(client, csrf_token, sku="ABC-999")

    resp = put_json(
        client,
        f"/api/produtos/{produto['id']}",
        _payload(nome="Nome novo", sku="abc-999"),  # mesmo SKU, caixa diferente
        csrf_token,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True


# --- Validações ---


def test_campos_obrigatorios(client, csrf_token):
    # nome ausente
    resp = post_json(client, "/api/produtos", _payload(nome=""), csrf_token)
    assert resp.status_code == 400
    assert resp.get_json()["ok"] is False

    # sku ausente
    resp = post_json(client, "/api/produtos", _payload(sku="   "), csrf_token)
    assert resp.status_code == 400
    assert "sku" in resp.get_json()["erro"].lower() or "código" in resp.get_json()["erro"].lower()

    # categoria ausente
    resp = post_json(client, "/api/produtos", _payload(categoria=""), csrf_token)
    assert resp.status_code == 400

    # qtd ausente
    resp = post_json(client, "/api/produtos", _payload(qtd=""), csrf_token)
    assert resp.status_code == 400

    # minimo ausente
    resp = post_json(client, "/api/produtos", _payload(minimo=None), csrf_token)
    assert resp.status_code == 400


def test_quantidade_e_minimo_inteiros_nao_negativos(client, csrf_token):
    # quantidade negativa
    resp = post_json(client, "/api/produtos", _payload(qtd=-1), csrf_token)
    assert resp.status_code == 400
    assert resp.get_json()["ok"] is False

    # minimo negativo
    resp = post_json(client, "/api/produtos", _payload(minimo=-5), csrf_token)
    assert resp.status_code == 400

    # quantidade decimal
    resp = post_json(client, "/api/produtos", _payload(qtd=1.5), csrf_token)
    assert resp.status_code == 400

    # mínimo decimal em string
    resp = post_json(client, "/api/produtos", _payload(minimo="2.7"), csrf_token)
    assert resp.status_code == 400

    # bool (Python bool é subclass de int, mas a API deve rejeitar)
    resp = post_json(client, "/api/produtos", _payload(qtd=True), csrf_token)
    assert resp.status_code == 400

    # string não numérica
    resp = post_json(client, "/api/produtos", _payload(qtd="abc"), csrf_token)
    assert resp.status_code == 400


def test_payload_invalido(client, csrf_token):
    # JSON malformado / não-objeto tratado como payload vazio => erro de validação
    resp = client.post(
        "/api/produtos",
        data="isto nao e json",
        content_type="application/json",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["ok"] is False

    # corpo vazio (sem JSON) => validação pega campos ausentes
    resp = client.post("/api/produtos", headers={"X-CSRF-Token": csrf_token})
    assert resp.status_code == 400
    assert resp.get_json()["ok"] is False
