-- Esquema do banco de dados (SQLite).
-- Aplicado de forma idempotente por init_db() / comando "flask init-db".

CREATE TABLE IF NOT EXISTS produto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL CHECK (trim(nome) <> ''),
    codigo TEXT NOT NULL COLLATE NOCASE CHECK (trim(codigo) <> ''),
    categoria TEXT NOT NULL CHECK (trim(categoria) <> ''),
    quantidade INTEGER NOT NULL DEFAULT 0
        CHECK (quantidade >= 0 AND quantidade = cast(quantidade AS INTEGER)),
    estoque_minimo INTEGER NOT NULL DEFAULT 0
        CHECK (estoque_minimo >= 0 AND estoque_minimo = cast(estoque_minimo AS INTEGER)),
    UNIQUE (codigo)
);

CREATE TABLE IF NOT EXISTS movimentacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'saida')),
    quantidade INTEGER NOT NULL
        CHECK (quantidade > 0 AND quantidade = cast(quantidade AS INTEGER)),
    saldo_resultante INTEGER NOT NULL
        CHECK (saldo_resultante >= 0 AND saldo_resultante = cast(saldo_resultante AS INTEGER)),
    criado_em TEXT NOT NULL,
    FOREIGN KEY (produto_id) REFERENCES produto(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_movimentacao_produto_id ON movimentacao(produto_id);
CREATE INDEX IF NOT EXISTS idx_movimentacao_criado_em ON movimentacao(criado_em);
