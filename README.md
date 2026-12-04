# G&G Clínica de Estética

Site institucional da **G&G Clínica de Estética**, com procedimentos, profissionais, avaliações, área de **cadastro e login** de clientes, **agendamento online** e um **painel da clínica** com a agenda e os cadastros.

Front-end em HTML, CSS e JavaScript puros; back-end em **Python (Flask)** com banco **SQLite**.

## Funcionalidades

- Página inicial com carrossel de fotos, seção "Sobre", procedimentos, profissionais e avaliações.
- **Cadastro** de cliente: nome, e-mail, data de nascimento, CPF, gênero e senha.
- **Login** por CPF e senha.
- **Sessão**: o cliente continua conectado por 7 dias (mesmo recarregando a página); o topo mostra "Olá, Nome" e o botão **Sair**.
- **Agendamento**: o cliente conectado escolhe procedimento, dia e um horário livre de **1 hora**; vê seus horários marcados e pode cancelar.
- **Painel da clínica** (`/admin`, só administradores): resumo (agendamentos de hoje e dos próximos 7 dias, total de cadastros e novos), agenda do dia hora a hora com navegação entre dias e cancelamento, e lista de cadastros com busca.
- Validações no navegador **e** no servidor: CPF (dígitos verificadores), e-mail, data de nascimento no passado e senha com no mínimo 6 caracteres.

### Regras da agenda

| Regra | Valor |
|---|---|
| Duração de cada atendimento | 1 hora |
| Segunda a sexta | 9h às 18h (último horário às 17h) |
| Sábado | 9h às 13h |
| Domingo | fechado |
| Antecedência máxima | 60 dias |
| Horários ativos por cliente | até 3 |
| Atendimentos por horário | 1 (agenda única da clínica) |

Esses valores ficam no começo de [`agenda.py`](agenda.py) e podem ser ajustados.

## Requisitos

- [Python](https://www.python.org/downloads/) 3.10 ou mais novo (testado no 3.12)
- `pip` (já vem com o Python)

## Como rodar

```bash
# 1. Baixe o projeto
git clone https://github.com/GeovaniOshiro/clinica-estetica.git
cd clinica-estetica

# 2. (Opcional, recomendado) crie um ambiente virtual
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Suba o servidor
python -m flask --app app run --host 127.0.0.1 --port 9876
```

Abra **http://127.0.0.1:9876** no navegador.

### Criar um administrador (para o painel)

O painel fica em **http://127.0.0.1:9876/admin**. Administradores são criados só pelo terminal, nunca pelo site:

```bash
python -m flask --app app criar-admin seu-usuario
```

O comando pede a senha (mínimo de 8 caracteres) sem mostrá-la na tela. Rodar de novo com o mesmo usuário troca a senha. Use `--gerar-senha` para o sistema criar uma senha aleatória.

Na primeira execução, o servidor cria sozinho dois arquivos locais (os dois estão no `.gitignore` e **não** devem ir para o GitHub):

| Arquivo | Para que serve |
|---|---|
| `clinica.db` | Banco SQLite com cadastros, agendamentos e administradores |
| `.secret_key` | Chave que protege o cookie de sessão |

> Para usar uma chave própria em vez do arquivo, defina a variável de ambiente `SECRET_KEY` antes de subir o servidor.

## Estrutura

```
clinica-estetica/
├── app.py              # Servidor Flask: páginas, cadastro, login e sessão
├── db.py               # Conexão com o SQLite e criação das tabelas
├── agenda.py           # Agendamento do cliente (horários de 1 hora)
├── admin.py            # Painel da clínica e comando criar-admin
├── requirements.txt    # Dependências Python
├── html/
│   ├── index-v5.html   # Página atual (a que o servidor entrega em "/")
│   ├── admin.html      # Painel da clínica ("/admin")
│   └── index*.html     # Versões anteriores do layout
├── css/
│   ├── style-v4.css    # Estilo usado pela página atual
│   ├── auth.css        # Login, cadastro, área do usuário e agendamento
│   ├── admin.css       # Painel da clínica
│   └── style*.css      # Estilos das versões anteriores
├── js/
│   ├── auth.js         # Modal de login/cadastro e sessão do cliente
│   ├── agenda.js       # Escolha de horário, confirmação e cancelamento
│   └── admin.js        # Painel: resumo, agenda do dia e cadastros
├── tests/              # Testes automáticos (unittest)
└── img/                # Fotos do site (+ CREDITOS-IMAGENS.txt)
```

## API

Todas as rotas recebem e devolvem JSON.

| Método | Rota | O que faz |
|---|---|---|
| `POST` | `/api/cadastro` | Cria a conta. Erros de validação: `400`; CPF já cadastrado: `409`. |
| `POST` | `/api/login` | Confere CPF e senha e inicia a sessão. Dados incorretos: `401`. |
| `GET` | `/api/sessao` | Informa se há alguém conectado: `{"logado": true, "nome": "..."}`. |
| `POST` | `/api/logout` | Encerra a sessão. |

**Agendamento** (exige cliente conectado; sem login: `401`)

| Método | Rota | O que faz |
|---|---|---|
| `GET` | `/api/agenda/opcoes` | Procedimentos e datas mínima/máxima. |
| `GET` | `/api/horarios?data=AAAA-MM-DD` | Horários do dia e se cada um está livre. |
| `GET` | `/api/agendamentos` | Horários marcados do próprio cliente. |
| `POST` | `/api/agendamentos` | Marca um horário (`procedimento`, `data`, `hora`). Horário ocupado ou limite atingido: `409`. |
| `POST` | `/api/agendamentos/<id>/cancelar` | Cancela um horário do próprio cliente (de outra pessoa: `404`). |

**Painel** (exige administrador; sem login de administrador: `401`)

| Método | Rota | O que faz |
|---|---|---|
| `POST` | `/api/admin/login` | Entra no painel. 5 erros em 15 min bloqueiam o IP: `429`. |
| `POST` | `/api/admin/logout` | Sai do painel. |
| `GET` | `/api/admin/sessao` | Informa se há administrador conectado. |
| `GET` | `/api/admin/resumo` | Números do resumo. |
| `GET` | `/api/admin/agenda?data=AAAA-MM-DD` | Agenda do dia, hora a hora. |
| `GET` | `/api/admin/cadastros` | Lista de cadastros. |
| `POST` | `/api/admin/agendamentos/<id>/cancelar` | Cancela qualquer agendamento. |

## Segurança

- Senhas guardadas apenas como **hash** (Werkzeug), nunca em texto puro.
- Consultas ao banco com parâmetros (sem SQL montado por texto).
- Login com a mesma mensagem para CPF inexistente e senha errada, para não revelar quem tem conta.
- Cookie de sessão `HttpOnly` (o JavaScript não lê) e `SameSite=Lax` (outros sites não o enviam em POSTs).
- Um horário nunca é reservado duas vezes, nem com dois pedidos simultâneos (índice único no banco).
- Cada cliente só vê e cancela os próprios agendamentos.
- Painel separado por login de administrador, criado só pelo terminal; bloqueio após 5 senhas erradas.
- O painel nunca recebe senha nem CPF completo: o CPF aparece mascarado (`***.982.247-**`).
- Dados digitados pelos clientes são exibidos sempre como texto (nunca como HTML).
- O servidor escuta só em `127.0.0.1`: o site fica acessível apenas no próprio computador.

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes usam um banco temporário (não tocam no `clinica.db`) e cobrem: acesso sem login, horário duplicado, isolamento entre clientes, entradas inválidas, limite de agendamentos, bloqueio do painel para clientes, bloqueio por tentativas de senha e CPF mascarado.

## Imagens

As fotos da clínica são **provisórias**, tiradas do Wikimedia Commons sob licenças livres (autores e licenças em [`img/CREDITOS-IMAGENS.txt`](img/CREDITOS-IMAGENS.txt)). As fotos das profissionais são quadros temporários. Para trocar, substitua os arquivos em `img/` mantendo os mesmos nomes.

## Próximos passos

- Fotos reais da clínica e das profissionais.
- Agenda por profissional (hoje é uma agenda única da clínica).
- Aviso de confirmação por e-mail ou WhatsApp.
- Ajuste do topo para telas de celular com o usuário conectado.
