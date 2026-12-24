# Sistema de estoque

Painel web simples para controle de estoque, feito com Flask e SQLite. A interface é em português e possui modo claro e escuro.

## O que o projeto faz

- Cadastro, edição e exclusão de produtos.
- Campos do produto: nome, código (SKU), categoria, quantidade e estoque mínimo.
- SKU único sem diferenciar maiúsculas/minúsculas (ex.: `ABC` e `abc` são o mesmo SKU).
- Movimentação de estoque por entrada/saída (+1/-1 na interface) com atualização imediata do saldo.
- Regra de saldo: saída maior que o disponível é bloqueada (o saldo nunca fica negativo).
- Histórico de movimentações (visão geral e por produto), com tipo, quantidade, data/hora e saldo resultante.
- Situação do produto: `Sem estoque` (quantidade = 0), `Estoque baixo` (quantidade > 0 e <= estoque mínimo) ou `Em dia` (quantidade > estoque mínimo).
- Busca por nome/SKU e filtro por situação.
- Alertas visuais para produtos com estoque baixo ou sem estoque.
- Alternância de tema claro/escuro (preferência salva no navegador).

## Stack

- **Backend:** Python + Flask
- **Banco:** SQLite (arquivo local em `instance/estoque.db`)
- **Frontend:** HTML, CSS e JavaScript (servidos pelo Flask)
- **Testes:** pytest

## Requisitos

- Python 3.11+ (recomendado)
- pip
- (Opcional) Docker + Docker Compose, para execução em container

## Como instalar e rodar localmente (PowerShell)

Na pasta do projeto:

```powershell
cd C:\Users\hcost\Desktop\sistema-estoque\sistema-estoque\estoque

# criar e ativar ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# instalar dependências
pip install -r requirements.txt

# inicializar o banco (cria as tabelas; idempotente, não apaga dados existentes)
flask --app app init-db

# subir a aplicação
flask --app app run
```

Abra no navegador: <http://127.0.0.1:5000/>

Observações:
- O banco SQLite é criado em `instance/estoque.db`.
- A aplicação também garante a criação das tabelas na inicialização (`init-db` é útil para inicialização explícita/reproduzível).
- Para usar uma chave de sessão própria em desenvolvimento, defina `SECRET_KEY` antes de rodar (opcional):

```powershell
$env:SECRET_KEY = "uma-chave-local-segura"
flask --app app run
```

## Como rodar os testes (PowerShell)

```powershell
cd C:\Users\hcost\Desktop\sistema-estoque\sistema-estoque\estoque
.\.venv\Scripts\Activate.ps1

pip install -r requirements-dev.txt
python -m pytest -v
```

Os testes usam um banco SQLite temporário isolado por teste (não usam `instance/estoque.db`).

## Como subir com Docker

Na pasta do projeto:

```powershell
docker compose down --remove-orphans
docker compose build --no-cache
docker compose up -d --force-recreate
```

Abra no navegador: <http://localhost:5000/>

Para acompanhar logs:

```powershell
docker compose logs -f
```

Para parar:

```powershell
docker compose down
```

O `docker-compose.yml` monta um volume nomeado (`estoque_instance`) para persistir o banco em `/app/instance`. A variável `SECRET_KEY` pode ser definida no ambiente; se não for, o compose usa um valor padrão apenas para desenvolvimento local.

## Estrutura (resumo)

```text
app/
  __init__.py      # app factory (create_app)
  db.py            # conexão SQLite e comando init-db
  routes.py        # rotas da página e API JSON
  schema.sql       # esquema do banco (idempotente)
  templates/
    index.html
  static/
    style.css
    app.js
tests/             # testes pytest
Dockerfile
docker-compose.yml
requirements.txt
requirements-dev.txt
```

## Segurança e limitações conhecidas

- **Segurança:** consultas SQL parametrizadas (`?`), validação no servidor, proteção CSRF nas ações que alteram estado (cadastro, edição, exclusão e movimentação) e tratamento de saída contra XSS (Jinja autoescape + escape no JS).
- **Segredo:** não há segredo hardcoded para produção; `SECRET_KEY` deve vir do ambiente. O fallback existente é apenas para desenvolvimento local.
- **Limitação (edição de quantidade):** o formulário de edição do produto permite alterar a quantidade diretamente, mas essa alteração **não** gera registro no histórico de movimentações. Para rastreabilidade, use os botões de entrada/saída (+/-).
- **Limitação (exclusão):** ao excluir um produto, seus registros de movimentação também são removidos (FK com `ON DELETE CASCADE` no SQLite).
- **Escopo:** projeto local/educacional, sem autenticação multiusuário e sem deploy/hospedagem configurados neste repositório.
