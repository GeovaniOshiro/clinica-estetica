"""Conexão com o banco SQLite e criação das tabelas."""
import os
import sqlite3
from pathlib import Path

from flask import g

BASE = Path(__file__).resolve().parent
# CLINICA_DB permite usar outro arquivo (ex.: nos testes) sem mexer no banco real
BANCO = Path(os.environ.get("CLINICA_DB") or BASE / "clinica.db")


def get_db():
    """Abre uma conexão com o banco, uma vez por requisição."""
    if "db" not in g:
        g.db = sqlite3.connect(BANCO)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def fechar_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def criar_tabelas():
    with sqlite3.connect(BANCO) as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT NOT NULL,
                nascimento TEXT NOT NULL,
                cpf TEXT NOT NULL UNIQUE,
                genero TEXT NOT NULL,
                senha_hash TEXT NOT NULL,
                criado_em TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS agendamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
                procedimento TEXT NOT NULL,
                data TEXT NOT NULL,
                hora INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'marcado'
                    CHECK (status IN ('marcado', 'cancelado')),
                criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                cancelado_em TEXT
            );

            -- Um horário só pode ter um agendamento ativo (vale até com dois pedidos ao mesmo tempo)
            CREATE UNIQUE INDEX IF NOT EXISTS agendamento_horario_unico
                ON agendamentos (data, hora) WHERE status = 'marcado';

            CREATE INDEX IF NOT EXISTS agendamento_por_usuario
                ON agendamentos (usuario_id, status);

            CREATE TABLE IF NOT EXISTS administradores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT NOT NULL UNIQUE,
                senha_hash TEXT NOT NULL,
                criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            """
        )
