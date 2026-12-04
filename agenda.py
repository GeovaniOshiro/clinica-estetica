"""Agendamento de avaliações pelo cliente (horários de 1 em 1 hora)."""
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Blueprint, jsonify, request, session

from db import get_db

bp = Blueprint("agenda", __name__)

PROCEDIMENTOS = {
    "facial": "Tratamentos faciais",
    "corporal": "Tratamentos corporais",
    "beleza": "Procedimentos de beleza",
}

# Hora de início de cada horário de 1 hora, por dia da semana (0 = segunda ... 6 = domingo).
# Ex.: range(9, 18) gera 9h, 10h, ..., 17h (o último termina às 18h). Domingo: fechado.
HORARIOS_POR_DIA = {
    0: range(9, 18),
    1: range(9, 18),
    2: range(9, 18),
    3: range(9, 18),
    4: range(9, 18),
    5: range(9, 13),
}
DIAS_DE_ANTECEDENCIA = 60  # até quantos dias à frente o cliente pode marcar
MAX_AGENDAMENTOS_ATIVOS = 3  # evita que uma pessoa reserve a agenda inteira


def horarios_do_dia(dia):
    return list(HORARIOS_POR_DIA.get(dia.weekday(), []))


def ja_passou(dia, hora):
    return datetime.combine(dia, datetime.min.time()) + timedelta(hours=hora) <= datetime.now()


def ler_data(texto):
    """Converte 'AAAA-MM-DD' em date e confere se está dentro da janela permitida."""
    try:
        dia = date.fromisoformat(texto or "")
    except ValueError:
        return None, "Informe uma data válida."
    hoje = date.today()
    if dia < hoje:
        return None, "Escolha uma data a partir de hoje."
    if dia > hoje + timedelta(days=DIAS_DE_ANTECEDENCIA):
        return None, f"Só é possível agendar com até {DIAS_DE_ANTECEDENCIA} dias de antecedência."
    return dia, None


def login_obrigatorio(func):
    @wraps(func)
    def envolta(*args, **kwargs):
        usuario_id = session.get("usuario_id")
        existe = usuario_id is not None and get_db().execute(
            "SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)
        ).fetchone()
        if not existe:
            session.pop("usuario_id", None)
            return jsonify(erro="Entre na sua conta para agendar."), 401
        return func(usuario_id, *args, **kwargs)

    return envolta


def formatar(linha):
    return {
        "id": linha["id"],
        "procedimento": PROCEDIMENTOS.get(linha["procedimento"], linha["procedimento"]),
        "data": linha["data"],
        "hora": linha["hora"],
    }


@bp.get("/api/agenda/opcoes")
def opcoes():
    hoje = date.today()
    return jsonify(
        procedimentos=[{"valor": k, "nome": v} for k, v in PROCEDIMENTOS.items()],
        data_minima=hoje.isoformat(),
        data_maxima=(hoje + timedelta(days=DIAS_DE_ANTECEDENCIA)).isoformat(),
    )


@bp.get("/api/horarios")
@login_obrigatorio
def horarios(_usuario_id):
    dia, erro = ler_data(request.args.get("data"))
    if erro:
        return jsonify(erro=erro), 400

    ocupados = {
        linha["hora"]
        for linha in get_db().execute(
            "SELECT hora FROM agendamentos WHERE data = ? AND status = 'marcado'",
            (dia.isoformat(),),
        )
    }
    lista = [
        {"hora": h, "livre": h not in ocupados and not ja_passou(dia, h)}
        for h in horarios_do_dia(dia)
    ]
    return jsonify(data=dia.isoformat(), fechado=not lista, horarios=lista)


@bp.get("/api/agendamentos")
@login_obrigatorio
def meus_agendamentos(usuario_id):
    linhas = get_db().execute(
        """
        SELECT id, procedimento, data, hora FROM agendamentos
        WHERE usuario_id = ? AND status = 'marcado' AND data >= ?
        ORDER BY data, hora
        """,
        (usuario_id, date.today().isoformat()),
    ).fetchall()
    return jsonify(agendamentos=[formatar(l) for l in linhas])


@bp.post("/api/agendamentos")
@login_obrigatorio
def agendar(usuario_id):
    dados = request.get_json(silent=True) or {}
    procedimento = dados.get("procedimento") or ""
    hora = dados.get("hora")

    if procedimento not in PROCEDIMENTOS:
        return jsonify(erro="Escolha um procedimento."), 400
    dia, erro = ler_data(dados.get("data"))
    if erro:
        return jsonify(erro=erro), 400
    if not isinstance(hora, int) or isinstance(hora, bool) or hora not in horarios_do_dia(dia):
        return jsonify(erro="Escolha um dos horários disponíveis."), 400
    if ja_passou(dia, hora):
        return jsonify(erro="Esse horário já passou. Escolha outro."), 400

    db = get_db()
    ativos = db.execute(
        "SELECT COUNT(*) FROM agendamentos WHERE usuario_id = ? AND status = 'marcado' AND data >= ?",
        (usuario_id, date.today().isoformat()),
    ).fetchone()[0]
    if ativos >= MAX_AGENDAMENTOS_ATIVOS:
        return jsonify(
            erro=f"Você já tem {MAX_AGENDAMENTOS_ATIVOS} agendamentos marcados. Cancele um para marcar outro."
        ), 409

    try:
        cursor = db.execute(
            "INSERT INTO agendamentos (usuario_id, procedimento, data, hora) VALUES (?, ?, ?, ?)",
            (usuario_id, procedimento, dia.isoformat(), hora),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(erro="Esse horário acabou de ser reservado. Escolha outro."), 409

    novo = db.execute(
        "SELECT id, procedimento, data, hora FROM agendamentos WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    return jsonify(mensagem="Agendamento confirmado!", agendamento=formatar(novo)), 201


@bp.post("/api/agendamentos/<int:agendamento_id>/cancelar")
@login_obrigatorio
def cancelar(usuario_id, agendamento_id):
    db = get_db()
    # O filtro por usuario_id garante que ninguém cancele o horário de outra pessoa
    cursor = db.execute(
        """
        UPDATE agendamentos SET status = 'cancelado', cancelado_em = datetime('now', 'localtime')
        WHERE id = ? AND usuario_id = ? AND status = 'marcado' AND data >= ?
        """,
        (agendamento_id, usuario_id, date.today().isoformat()),
    )
    db.commit()
    if cursor.rowcount == 0:
        return jsonify(erro="Agendamento não encontrado."), 404
    return jsonify(mensagem="Agendamento cancelado."), 200
