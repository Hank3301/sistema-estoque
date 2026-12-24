import re
import secrets
from sqlite3 import IntegrityError

from flask import Blueprint, jsonify, render_template, request, session

from .db import get_db

bp = Blueprint("main", __name__)


# -----------------------------
# CSRF
# -----------------------------

def _get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["csrf_token"] = token
    return token


def _csrf_valido():
    token_esperado = session.get("csrf_token")
    token_enviado = request.headers.get("X-CSRF-Token")
    if not token_enviado and request.form:
        token_enviado = request.form.get("csrf_token")
    if not token_esperado or not token_enviado:
        return False
    return secrets.compare_digest(token_esperado, token_enviado)


def _erro_csrf():
    return (
        jsonify(
            {
                "ok": False,
                "erro": "Sessão inválida ou token CSRF ausente. Recarregue a página e tente novamente.",
            }
        ),
        403,
    )


# -----------------------------
# Serialização / leitura
# -----------------------------

def _produto_para_dict(linha):
    return {
        "id": linha["id"],
        "nome": linha["nome"],
        "sku": linha["codigo"],
        "categoria": linha["categoria"],
        "qtd": linha["quantidade"],
        "minimo": linha["estoque_minimo"],
    }


def _listar_produtos():
    db = get_db()
    linhas = db.execute(
        "SELECT id, nome, codigo, categoria, quantidade, estoque_minimo "
        "FROM produto ORDER BY id ASC"
    ).fetchall()
    return [_produto_para_dict(linha) for linha in linhas]


def _buscar_produto(produto_id):
    db = get_db()
    linha = db.execute(
        "SELECT id, nome, codigo, categoria, quantidade, estoque_minimo "
        "FROM produto WHERE id = ?",
        (produto_id,),
    ).fetchone()
    return _produto_para_dict(linha) if linha else None


# -----------------------------
# Validação
# -----------------------------

def _parse_int(valor, nome_campo):
    if valor is None or (isinstance(valor, str) and valor.strip() == ""):
        return None, f"{nome_campo} é obrigatório."
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        return None, f"{nome_campo} deve ser um número inteiro maior ou igual a zero."
    if isinstance(valor, float):
        if not valor.is_integer():
            return None, f"{nome_campo} deve ser um número inteiro maior ou igual a zero."
        valor = int(valor)
    if isinstance(valor, str):
        valor = valor.strip()
        if not re.fullmatch(r"\d+", valor):
            return None, f"{nome_campo} deve ser um número inteiro maior ou igual a zero."
        valor = int(valor)
    if valor < 0:
        return None, f"{nome_campo} deve ser maior ou igual a zero."
    return valor, None


def _dados_requisicao():
    if request.is_json:
        dados = request.get_json(silent=True)
        if isinstance(dados, dict):
            return dados
        return {}
    return request.form.to_dict()


def _validar_produto(dados):
    nome = dados.get("nome")
    sku = dados.get("sku")
    categoria = dados.get("categoria")

    nome = nome.strip() if isinstance(nome, str) else ""
    sku = sku.strip() if isinstance(sku, str) else ""
    categoria = categoria.strip() if isinstance(categoria, str) else ""

    erros = []
    if not nome:
        erros.append("O nome é obrigatório.")
    elif len(nome) > 80:
        erros.append("O nome deve ter no máximo 80 caracteres.")

    if not sku:
        erros.append("O código (SKU) é obrigatório.")
    elif len(sku) > 20:
        erros.append("O código (SKU) deve ter no máximo 20 caracteres.")

    if not categoria:
        erros.append("A categoria é obrigatória.")
    elif len(categoria) > 40:
        erros.append("A categoria deve ter no máximo 40 caracteres.")

    qtd, erro_qtd = _parse_int(dados.get("qtd"), "A quantidade")
    if erro_qtd:
        erros.append(erro_qtd)

    minimo, erro_minimo = _parse_int(dados.get("minimo"), "O estoque mínimo")
    if erro_minimo:
        erros.append(erro_minimo)

    if erros:
        return None, erros[0]

    return {
        "nome": nome,
        "sku": sku,
        "categoria": categoria,
        "qtd": qtd,
        "minimo": minimo,
    }, None


def _sku_duplicado(sku, ignorar_id=None):
    db = get_db()
    if ignorar_id is None:
        linha = db.execute(
            "SELECT id FROM produto WHERE codigo = ?",
            (sku,),
        ).fetchone()
    else:
        linha = db.execute(
            "SELECT id FROM produto WHERE codigo = ? AND id <> ?",
            (sku, ignorar_id),
        ).fetchone()
    return linha is not None


# -----------------------------
# Rotas
# -----------------------------

@bp.get("/")
def index():
    produtos = _listar_produtos()
    return render_template("index.html", produtos=produtos, csrf_token=_get_csrf_token())


@bp.get("/api/produtos")
def listar_produtos():
    return jsonify({"ok": True, "produtos": _listar_produtos()})


@bp.post("/api/produtos")
def criar_produto():
    if not _csrf_valido():
        return _erro_csrf()

    dados, erro = _validar_produto(_dados_requisicao())
    if erro:
        return jsonify({"ok": False, "erro": erro}), 400

    if _sku_duplicado(dados["sku"]):
        return jsonify({"ok": False, "erro": "Já existe um produto com esse código (SKU)."}), 409

    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO produto (nome, codigo, categoria, quantidade, estoque_minimo) "
            "VALUES (?, ?, ?, ?, ?)",
            (dados["nome"], dados["sku"], dados["categoria"], dados["qtd"], dados["minimo"]),
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        # Garante mensagem amigável mesmo em condição de corrida.
        if _sku_duplicado(dados["sku"]):
            return jsonify({"ok": False, "erro": "Já existe um produto com esse código (SKU)."}), 409
        return (
            jsonify(
                {
                    "ok": False,
                    "erro": "Não foi possível cadastrar o produto. Verifique os dados e tente novamente.",
                }
            ),
            400,
        )

    produto = _buscar_produto(cursor.lastrowid)
    return jsonify({"ok": True, "produto": produto, "produtos": _listar_produtos()}), 201


@bp.put("/api/produtos/<int:produto_id>")
def atualizar_produto(produto_id):
    if not _csrf_valido():
        return _erro_csrf()

    existente = _buscar_produto(produto_id)
    if not existente:
        return jsonify({"ok": False, "erro": "Produto não encontrado."}), 404

    dados, erro = _validar_produto(_dados_requisicao())
    if erro:
        return jsonify({"ok": False, "erro": erro}), 400

    if _sku_duplicado(dados["sku"], ignorar_id=produto_id):
        return jsonify({"ok": False, "erro": "Já existe um produto com esse código (SKU)."}), 409

    db = get_db()
    try:
        db.execute(
            "UPDATE produto SET nome = ?, codigo = ?, categoria = ?, quantidade = ?, estoque_minimo = ? "
            "WHERE id = ?",
            (
                dados["nome"],
                dados["sku"],
                dados["categoria"],
                dados["qtd"],
                dados["minimo"],
                produto_id,
            ),
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        if _sku_duplicado(dados["sku"], ignorar_id=produto_id):
            return jsonify({"ok": False, "erro": "Já existe um produto com esse código (SKU)."}), 409
        return (
            jsonify(
                {
                    "ok": False,
                    "erro": "Não foi possível atualizar o produto. Verifique os dados e tente novamente.",
                }
            ),
            400,
        )

    produto = _buscar_produto(produto_id)
    return jsonify({"ok": True, "produto": produto, "produtos": _listar_produtos()})


@bp.delete("/api/produtos/<int:produto_id>")
def excluir_produto(produto_id):
    if not _csrf_valido():
        return _erro_csrf()

    existente = _buscar_produto(produto_id)
    if not existente:
        return jsonify({"ok": False, "erro": "Produto não encontrado."}), 404

    db = get_db()
    db.execute("DELETE FROM produto WHERE id = ?", (produto_id,))
    db.commit()
    return jsonify({"ok": True, "produtos": _listar_produtos()})
