import os
import re
import secrets
import sqlite3
from datetime import date, timedelta

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

import admin
import agenda
from db import BASE, criar_tabelas, fechar_db, get_db

ARQUIVO_CHAVE = BASE / ".secret_key"
GENEROS = {"feminino", "masculino", "outro", "nao-informar"}


def carregar_chave_secreta():
    """Usa SECRET_KEY do ambiente; sem ela, gera uma chave e guarda em .secret_key (fora do código)."""
    chave = os.environ.get("SECRET_KEY")
    if chave:
        return chave
    if ARQUIVO_CHAVE.exists():
        return ARQUIVO_CHAVE.read_text(encoding="utf-8").strip()
    chave = secrets.token_hex(32)
    ARQUIVO_CHAVE.write_text(chave, encoding="utf-8")
    return chave


app = Flask(__name__)
app.config.update(
    SECRET_KEY=carregar_chave_secreta(),
    SESSION_COOKIE_HTTPONLY=True,  # o JavaScript da página não consegue ler o cookie
    SESSION_COOKIE_SAMESITE="Lax",  # outros sites não enviam o cookie em POSTs
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)


app.teardown_appcontext(fechar_db)
app.register_blueprint(agenda.bp)
app.register_blueprint(admin.bp)


# ===== Validações (sempre feitas no servidor, mesmo que o JS já tenha checado) =====
def somente_digitos(valor):
    return re.sub(r"\D", "", valor or "")


def cpf_valido(cpf):
    n = somente_digitos(cpf)
    if len(n) != 11 or n == n[0] * 11:
        return False
    for t in (9, 10):
        soma = sum(int(n[i]) * (t + 1 - i) for i in range(t))
        digito = ((soma * 10) % 11) % 10
        if digito != int(n[t]):
            return False
    return True


def email_valido(email):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or "") is not None


# ===== Páginas e arquivos estáticos =====
@app.route("/")
def inicio():
    return send_from_directory(BASE / "html", "index-v5.html")


@app.route("/css/<path:arquivo>")
def css(arquivo):
    return send_from_directory(BASE / "css", arquivo)


@app.route("/js/<path:arquivo>")
def js(arquivo):
    return send_from_directory(BASE / "js", arquivo)


@app.route("/img/<path:arquivo>")
def img(arquivo):
    return send_from_directory(BASE / "img", arquivo)


# ===== API =====
@app.post("/api/cadastro")
def cadastro():
    dados = request.get_json(silent=True) or {}

    nome = (dados.get("nome") or "").strip()
    email = (dados.get("email") or "").strip().lower()
    nascimento_texto = dados.get("nascimento") or ""
    cpf = somente_digitos(dados.get("cpf"))
    genero = dados.get("genero") or ""
    senha = dados.get("senha") or ""

    erros = []
    if not nome:
        erros.append("Informe o nome.")
    if not email_valido(email):
        erros.append("Informe um e-mail válido.")

    nascimento = None
    try:
        nascimento = date.fromisoformat(nascimento_texto)
        if nascimento > date.today():
            erros.append("A data de nascimento não pode ser no futuro.")
    except ValueError:
        erros.append("Informe uma data de nascimento válida.")

    if not cpf_valido(cpf):
        erros.append("Informe um CPF válido.")
    if genero not in GENEROS:
        erros.append("Selecione um gênero.")
    if len(senha) < 6:
        erros.append("A senha precisa ter no mínimo 6 caracteres.")

    if erros:
        return jsonify(erros=erros), 400

    db = get_db()
    if db.execute("SELECT 1 FROM usuarios WHERE cpf = ?", (cpf,)).fetchone():
        return jsonify(erro="Já existe uma conta com este CPF."), 409

    try:
        db.execute(
            """
            INSERT INTO usuarios (nome, email, nascimento, cpf, genero, senha_hash)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nome, email, nascimento.isoformat(), cpf, genero, generate_password_hash(senha)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        # Caso dois cadastros com o mesmo CPF cheguem ao mesmo tempo
        return jsonify(erro="Já existe uma conta com este CPF."), 409

    return jsonify(mensagem="Conta criada com sucesso! Entre com seu CPF e senha."), 201


@app.post("/api/login")
def login():
    dados = request.get_json(silent=True) or {}
    cpf = somente_digitos(dados.get("cpf"))
    senha = dados.get("senha") or ""

    if not cpf_valido(cpf):
        return jsonify(erro="Informe um CPF válido."), 400

    usuario = get_db().execute(
        "SELECT id, nome, senha_hash FROM usuarios WHERE cpf = ?", (cpf,)
    ).fetchone()

    # Mensagem igual para CPF inexistente e senha errada, para não revelar contas
    if usuario is None or not check_password_hash(usuario["senha_hash"], senha):
        return jsonify(erro="CPF ou senha incorretos."), 401

    # Mantém o cliente conectado por 7 dias
    session.permanent = True
    session["usuario_id"] = usuario["id"]

    return jsonify(mensagem=f"Bem-vindo, {usuario['nome']}!", nome=usuario["nome"]), 200


@app.get("/api/sessao")
def sessao():
    """Diz à página se há alguém conectado, para mostrar o nome no topo."""
    usuario_id = session.get("usuario_id")
    if usuario_id is None:
        return jsonify(logado=False), 200

    usuario = get_db().execute(
        "SELECT nome FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    if usuario is None:
        # A conta não existe mais: descarta a sessão
        session.pop("usuario_id", None)
        return jsonify(logado=False), 200

    return jsonify(logado=True, nome=usuario["nome"]), 200


@app.post("/api/logout")
def logout():
    session.pop("usuario_id", None)
    return jsonify(mensagem="Você saiu da sua conta."), 200


criar_tabelas()

if __name__ == "__main__":
    app.run(debug=True)
