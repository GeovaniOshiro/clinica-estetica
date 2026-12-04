"""Dashboard da clínica: agenda hora a hora e lista de cadastros (só para administradores)."""
import secrets
import time
from datetime import date, timedelta
from functools import wraps

import click
from flask import Blueprint, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

from agenda import PROCEDIMENTOS, horarios_do_dia
from db import BASE, get_db

bp = Blueprint("admin", __name__, cli_group=None)  # comando fica em "flask criar-admin"

# Proteção contra adivinhação de senha: 5 erros por IP a cada 15 minutos
TENTATIVAS_MAXIMAS = 5
JANELA_SEGUNDOS = 15 * 60
falhas_por_ip = {}

# Hash usado quando o usuário não existe, para a resposta levar o mesmo tempo
HASH_FALSO = generate_password_hash(secrets.token_hex(16))


def mascarar_cpf(cpf):
    """Mostra só o miolo do CPF: ***.982.247-**"""
    return f"***.{cpf[3:6]}.{cpf[6:9]}-**" if len(cpf) == 11 else "***"


def admin_obrigatorio(func):
    @wraps(func)
    def envolta(*args, **kwargs):
        admin_id = session.get("admin_id")
        existe = admin_id is not None and get_db().execute(
            "SELECT 1 FROM administradores WHERE id = ?", (admin_id,)
        ).fetchone()
        if not existe:
            session.pop("admin_id", None)
            return jsonify(erro="Acesso restrito à administração."), 401
        return func(*args, **kwargs)

    return envolta


def bloqueado(ip):
    agora = time.time()
    recentes = [t for t in falhas_por_ip.get(ip, []) if agora - t < JANELA_SEGUNDOS]
    falhas_por_ip[ip] = recentes
    return len(recentes) >= TENTATIVAS_MAXIMAS


# ===== Página =====
@bp.get("/admin")
def pagina():
    return send_from_directory(BASE / "html", "admin.html")


# ===== Login do administrador =====
@bp.post("/api/admin/login")
def login():
    ip = request.remote_addr or "?"
    if bloqueado(ip):
        return jsonify(erro="Muitas tentativas. Aguarde 15 minutos e tente de novo."), 429

    dados = request.get_json(silent=True) or {}
    usuario = (dados.get("usuario") or "").strip().lower()
    senha = dados.get("senha") or ""

    admin = get_db().execute(
        "SELECT id, senha_hash FROM administradores WHERE usuario = ?", (usuario,)
    ).fetchone()
    senha_ok = check_password_hash(admin["senha_hash"] if admin else HASH_FALSO, senha)

    if admin is None or not senha_ok:
        falhas_por_ip.setdefault(ip, []).append(time.time())
        return jsonify(erro="Usuário ou senha incorretos."), 401

    falhas_por_ip.pop(ip, None)
    session.permanent = True
    session["admin_id"] = admin["id"]
    return jsonify(mensagem="Bem-vindo ao painel."), 200


@bp.post("/api/admin/logout")
def logout():
    session.pop("admin_id", None)
    return jsonify(mensagem="Você saiu do painel."), 200


@bp.get("/api/admin/sessao")
def sessao():
    admin_id = session.get("admin_id")
    admin = admin_id is not None and get_db().execute(
        "SELECT usuario FROM administradores WHERE id = ?", (admin_id,)
    ).fetchone()
    if not admin:
        return jsonify(logado=False), 200
    return jsonify(logado=True, usuario=admin["usuario"]), 200


# ===== Dados do dashboard =====
@bp.get("/api/admin/resumo")
@admin_obrigatorio
def resumo():
    db = get_db()
    hoje = date.today()
    em_7_dias = (hoje + timedelta(days=7)).isoformat()

    def contar(sql, *params):
        return db.execute(sql, params).fetchone()[0]

    return jsonify(
        cadastros=contar("SELECT COUNT(*) FROM usuarios"),
        cadastros_7_dias=contar(
            "SELECT COUNT(*) FROM usuarios WHERE datetime(criado_em, 'localtime') >= datetime('now', 'localtime', '-7 days')"
        ),
        agendamentos_hoje=contar(
            "SELECT COUNT(*) FROM agendamentos WHERE status = 'marcado' AND data = ?", hoje.isoformat()
        ),
        agendamentos_7_dias=contar(
            "SELECT COUNT(*) FROM agendamentos WHERE status = 'marcado' AND data >= ? AND data < ?",
            hoje.isoformat(),
            em_7_dias,
        ),
    )


@bp.get("/api/admin/agenda")
@admin_obrigatorio
def agenda_do_dia():
    try:
        dia = date.fromisoformat(request.args.get("data") or date.today().isoformat())
    except ValueError:
        return jsonify(erro="Data inválida."), 400

    linhas = get_db().execute(
        """
        SELECT a.id, a.hora, a.procedimento, a.criado_em, u.nome, u.email, u.cpf
        FROM agendamentos a JOIN usuarios u ON u.id = a.usuario_id
        WHERE a.data = ? AND a.status = 'marcado'
        """,
        (dia.isoformat(),),
    ).fetchall()
    por_hora = {l["hora"]: l for l in linhas}

    # Horas do expediente + qualquer hora fora dele que tenha agendamento (ex.: expediente mudou)
    horas = sorted(set(horarios_do_dia(dia)) | set(por_hora))
    horarios = []
    for h in horas:
        l = por_hora.get(h)
        horarios.append(
            {
                "hora": h,
                "agendamento": l
                and {
                    "id": l["id"],
                    "cliente": l["nome"],
                    "email": l["email"],
                    "cpf": mascarar_cpf(l["cpf"]),
                    "procedimento": PROCEDIMENTOS.get(l["procedimento"], l["procedimento"]),
                    "criado_em": l["criado_em"],
                },
            }
        )
    return jsonify(data=dia.isoformat(), fechado=not horarios_do_dia(dia), horarios=horarios)


@bp.get("/api/admin/cadastros")
@admin_obrigatorio
def cadastros():
    linhas = get_db().execute(
        """
        SELECT u.id, u.nome, u.email, u.cpf, u.nascimento, u.genero,
               datetime(u.criado_em, 'localtime') AS criado_em,
               (SELECT COUNT(*) FROM agendamentos a
                 WHERE a.usuario_id = u.id AND a.status = 'marcado' AND a.data >= ?) AS agendamentos
        FROM usuarios u
        ORDER BY u.id DESC
        """,
        (date.today().isoformat(),),
    ).fetchall()
    return jsonify(
        cadastros=[
            {
                "id": l["id"],
                "nome": l["nome"],
                "email": l["email"],
                "cpf": mascarar_cpf(l["cpf"]),
                "nascimento": l["nascimento"],
                "genero": l["genero"],
                "criado_em": l["criado_em"],
                "agendamentos": l["agendamentos"],
            }
            for l in linhas
        ]
    )


@bp.post("/api/admin/agendamentos/<int:agendamento_id>/cancelar")
@admin_obrigatorio
def cancelar(agendamento_id):
    db = get_db()
    cursor = db.execute(
        """
        UPDATE agendamentos SET status = 'cancelado', cancelado_em = datetime('now', 'localtime')
        WHERE id = ? AND status = 'marcado'
        """,
        (agendamento_id,),
    )
    db.commit()
    if cursor.rowcount == 0:
        return jsonify(erro="Agendamento não encontrado."), 404
    return jsonify(mensagem="Agendamento cancelado."), 200


# ===== Comando para criar administrador (só pelo terminal, nunca pela internet) =====
@bp.cli.command("criar-admin", help="Cria ou troca a senha de um administrador do painel.")
@click.argument("usuario")
@click.option("--gerar-senha", is_flag=True, help="Gera uma senha aleatória e mostra uma única vez.")
def criar_admin(usuario, gerar_senha):
    usuario = usuario.strip().lower()
    if gerar_senha:
        senha = secrets.token_urlsafe(12)
    else:
        senha = click.prompt("Senha (mínimo 8 caracteres)", hide_input=True, confirmation_prompt="Repita a senha")
    if len(senha) < 8:
        raise click.ClickException("A senha precisa ter no mínimo 8 caracteres.")

    db = get_db()
    db.execute(
        """
        INSERT INTO administradores (usuario, senha_hash) VALUES (?, ?)
        ON CONFLICT (usuario) DO UPDATE SET senha_hash = excluded.senha_hash
        """,
        (usuario, generate_password_hash(senha)),
    )
    db.commit()
    click.echo(f"Administrador '{usuario}' pronto. Acesse /admin para entrar.")
    if gerar_senha:
        click.echo(f"Senha gerada (anote, ela não será mostrada de novo): {senha}")
