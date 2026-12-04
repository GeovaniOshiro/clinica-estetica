"""Testes de agendamento e do painel. Rodar com:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

# Banco e chave temporários ANTES de importar o app (nunca toca no clinica.db real)
_tmp = tempfile.mkdtemp()
os.environ["CLINICA_DB"] = os.path.join(_tmp, "teste.db")
os.environ["SECRET_KEY"] = "chave-so-para-testes"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import admin  # noqa: E402
from app import app  # noqa: E402

CPF_A = "52998224725"
CPF_B = "11144477735"


def proximo_dia_util(a_partir_de=1):
    d = date.today() + timedelta(days=a_partir_de)
    while d.weekday() > 4:  # pula sábado e domingo
        d += timedelta(days=1)
    return d


def proximo_domingo():
    d = date.today() + timedelta(days=1)
    while d.weekday() != 6:
        d += timedelta(days=1)
    return d


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        runner = app.test_cli_runner()
        # Cadastra dois clientes e um administrador (uma vez para a classe)
        c = app.test_client()
        for nome, cpf in (("Ana Teste", CPF_A), ("Bruno Teste", CPF_B)):
            c.post("/api/cadastro", json={
                "nome": nome, "email": f"{nome.split()[0].lower()}@gmail.com", "nascimento": "1990-01-01",
                "cpf": cpf, "genero": "outro", "senha": "123456",
            })
        r = runner.invoke(args=["criar-admin", "gerente"], input="senha-forte-1\nsenha-forte-1\n")
        assert "pronto" in r.output, r.output

    def setUp(self):
        admin.falhas_por_ip.clear()

    def cliente(self, cpf):
        c = app.test_client()
        r = c.post("/api/login", json={"cpf": cpf, "senha": "123456"})
        self.assertEqual(r.status_code, 200)
        return c

    def administrador(self):
        c = app.test_client()
        r = c.post("/api/admin/login", json={"usuario": "gerente", "senha": "senha-forte-1"})
        self.assertEqual(r.status_code, 200)
        return c


class TestAgendamentoCliente(Base):
    def test_sem_login_nao_ve_nem_agenda(self):
        c = app.test_client()
        dia = proximo_dia_util().isoformat()
        self.assertEqual(c.get(f"/api/horarios?data={dia}").status_code, 401)
        self.assertEqual(c.post("/api/agendamentos", json={"procedimento": "facial", "data": dia, "hora": 9}).status_code, 401)
        self.assertEqual(c.get("/api/agendamentos").status_code, 401)

    def test_horarios_de_uma_em_uma_hora(self):
        c = self.cliente(CPF_A)
        r = c.get(f"/api/horarios?data={proximo_dia_util(20).isoformat()}").get_json()
        self.assertEqual([h["hora"] for h in r["horarios"]], list(range(9, 18)))

    def test_domingo_fechado(self):
        c = self.cliente(CPF_A)
        r = c.get(f"/api/horarios?data={proximo_domingo().isoformat()}").get_json()
        self.assertTrue(r["fechado"])
        r = c.post("/api/agendamentos", json={"procedimento": "facial", "data": proximo_domingo().isoformat(), "hora": 10})
        self.assertEqual(r.status_code, 400)

    def test_entradas_invalidas(self):
        c = self.cliente(CPF_A)
        dia = proximo_dia_util(2).isoformat()
        casos = [
            {"procedimento": "inexistente", "data": dia, "hora": 10},
            {"procedimento": "facial", "data": "ontem", "hora": 10},
            {"procedimento": "facial", "data": (date.today() - timedelta(days=1)).isoformat(), "hora": 10},
            {"procedimento": "facial", "data": (date.today() + timedelta(days=90)).isoformat(), "hora": 10},
            {"procedimento": "facial", "data": dia, "hora": 7},
            {"procedimento": "facial", "data": dia, "hora": "10"},
            {"procedimento": "facial", "data": dia, "hora": True},
            {},
        ]
        for dados in casos:
            with self.subTest(dados=dados):
                self.assertEqual(c.post("/api/agendamentos", json=dados).status_code, 400)

    def test_mesmo_horario_nao_pode_ser_reservado_duas_vezes(self):
        dia = proximo_dia_util(3).isoformat()
        a, b = self.cliente(CPF_A), self.cliente(CPF_B)
        self.assertEqual(a.post("/api/agendamentos", json={"procedimento": "facial", "data": dia, "hora": 14}).status_code, 201)
        self.assertEqual(b.post("/api/agendamentos", json={"procedimento": "beleza", "data": dia, "hora": 14}).status_code, 409)
        livres = {h["hora"]: h["livre"] for h in b.get(f"/api/horarios?data={dia}").get_json()["horarios"]}
        self.assertFalse(livres[14])
        self.assertTrue(livres[15])

    def test_cliente_nao_cancela_nem_ve_horario_de_outro(self):
        dia = proximo_dia_util(4).isoformat()
        a, b = self.cliente(CPF_A), self.cliente(CPF_B)
        ag = a.post("/api/agendamentos", json={"procedimento": "corporal", "data": dia, "hora": 11}).get_json()["agendamento"]
        self.assertNotIn(ag["id"], [x["id"] for x in b.get("/api/agendamentos").get_json()["agendamentos"]])
        self.assertEqual(b.post(f"/api/agendamentos/{ag['id']}/cancelar").status_code, 404)
        # A dona do horário consegue cancelar, e o horário volta a ficar livre
        self.assertEqual(a.post(f"/api/agendamentos/{ag['id']}/cancelar").status_code, 200)
        livres = {h["hora"]: h["livre"] for h in a.get(f"/api/horarios?data={dia}").get_json()["horarios"]}
        self.assertTrue(livres[11])

    def test_limite_de_agendamentos_ativos(self):
        c = self.cliente(CPF_B)
        dia = proximo_dia_util(10).isoformat()
        ja_tem = len(c.get("/api/agendamentos").get_json()["agendamentos"])
        for i in range(3 - ja_tem):
            self.assertEqual(c.post("/api/agendamentos", json={"procedimento": "facial", "data": dia, "hora": 9 + i}).status_code, 201)
        self.assertEqual(c.post("/api/agendamentos", json={"procedimento": "facial", "data": dia, "hora": 16}).status_code, 409)
        for ag in c.get("/api/agendamentos").get_json()["agendamentos"]:  # limpa para os outros testes
            c.post(f"/api/agendamentos/{ag['id']}/cancelar")


class TestPainelAdmin(Base):
    ROTAS = ["/api/admin/resumo", "/api/admin/agenda", "/api/admin/cadastros"]

    def test_sem_login_e_cliente_comum_nao_acessam(self):
        for c in (app.test_client(), self.cliente(CPF_A)):
            for rota in self.ROTAS:
                with self.subTest(rota=rota):
                    self.assertEqual(c.get(rota).status_code, 401)
            self.assertEqual(c.post("/api/admin/agendamentos/1/cancelar").status_code, 401)

    def test_senha_errada_e_bloqueio_por_tentativas(self):
        c = app.test_client()
        for _ in range(5):
            self.assertEqual(c.post("/api/admin/login", json={"usuario": "gerente", "senha": "x"}).status_code, 401)
        r = c.post("/api/admin/login", json={"usuario": "gerente", "senha": "senha-forte-1"})
        self.assertEqual(r.status_code, 429)  # bloqueado mesmo com a senha certa

    def test_agenda_mostra_cliente_com_cpf_mascarado(self):
        dia = proximo_dia_util(5).isoformat()
        self.cliente(CPF_A).post("/api/agendamentos", json={"procedimento": "facial", "data": dia, "hora": 10})
        agenda = self.administrador().get(f"/api/admin/agenda?data={dia}").get_json()
        self.assertEqual(len(agenda["horarios"]), 9)
        ag = next(h["agendamento"] for h in agenda["horarios"] if h["hora"] == 10)
        self.assertEqual(ag["cliente"], "Ana Teste")
        self.assertEqual(ag["cpf"], "***.982.247-**")
        self.assertNotIn(CPF_A, str(agenda))

    def test_cadastros_sem_senha_e_sem_cpf_completo(self):
        dados = self.administrador().get("/api/admin/cadastros").get_json()["cadastros"]
        self.assertEqual({c["nome"] for c in dados}, {"Ana Teste", "Bruno Teste"})
        texto = str(dados)
        self.assertNotIn("senha", texto)
        self.assertNotIn(CPF_A, texto)

    def test_admin_cancela_e_resumo_atualiza(self):
        hoje_mais = proximo_dia_util(6).isoformat()
        r = self.cliente(CPF_B).post("/api/agendamentos", json={"procedimento": "beleza", "data": hoje_mais, "hora": 13})
        ag_id = r.get_json()["agendamento"]["id"]
        adm = self.administrador()
        self.assertEqual(adm.post(f"/api/admin/agendamentos/{ag_id}/cancelar").status_code, 200)
        self.assertEqual(adm.post(f"/api/admin/agendamentos/{ag_id}/cancelar").status_code, 404)
        resumo = adm.get("/api/admin/resumo").get_json()
        self.assertEqual(resumo["cadastros"], 2)

    def test_login_de_cliente_e_admin_convivem(self):
        c = self.administrador()
        c.post("/api/login", json={"cpf": CPF_A, "senha": "123456"})
        self.assertEqual(c.get("/api/admin/resumo").status_code, 200)
        c.post("/api/logout")
        self.assertEqual(c.get("/api/admin/resumo").status_code, 200)
        self.assertFalse(c.get("/api/sessao").get_json()["logado"])

    def test_criar_admin_recusa_senha_curta(self):
        r = app.test_cli_runner().invoke(args=["criar-admin", "curto"], input="123\n123\n")
        self.assertNotEqual(r.exit_code, 0)
        self.assertIn("8 caracteres", r.output)


if __name__ == "__main__":
    unittest.main()
