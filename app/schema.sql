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
