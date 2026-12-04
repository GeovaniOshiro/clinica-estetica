# G&G Clínica de Estética

Site institucional da **G&G Clínica de Estética**, com procedimentos, profissionais, avaliações e área de **cadastro e login** de clientes.

Front-end em HTML, CSS e JavaScript puros; back-end em **Python (Flask)** com banco **SQLite**.

## Funcionalidades

- Página inicial com carrossel de fotos, seção "Sobre", procedimentos, profissionais e avaliações.
- **Cadastro** de cliente: nome, e-mail, data de nascimento, CPF, gênero e senha.
- **Login** por CPF e senha.
- **Sessão**: o cliente continua conectado por 7 dias (mesmo recarregando a página); o topo mostra "Olá, Nome" e o botão **Sair**.
- Validações no navegador **e** no servidor: CPF (dígitos verificadores), e-mail, data de nascimento no passado e senha com no mínimo 6 caracteres.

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

Na primeira execução, o servidor cria sozinho dois arquivos locais (os dois estão no `.gitignore` e **não** devem ir para o GitHub):

| Arquivo | Para que serve |
|---|---|
| `clinica.db` | Banco SQLite com os cadastros |
| `.secret_key` | Chave que protege o cookie de sessão |

> Para usar uma chave própria em vez do arquivo, defina a variável de ambiente `SECRET_KEY` antes de subir o servidor.

## Estrutura

```
clinica-estetica/
├── app.py              # Servidor Flask: páginas, API, banco e sessão
├── requirements.txt    # Dependências Python
├── html/
│   ├── index-v5.html   # Página atual (a que o servidor entrega em "/")
│   └── index*.html     # Versões anteriores do layout
├── css/
│   ├── style-v4.css    # Estilo usado pela página atual
│   ├── auth.css        # Estilo do login, cadastro e área do usuário
│   └── style*.css      # Estilos das versões anteriores
├── js/
│   └── auth.js         # Abre o modal, valida campos, chama a API e controla a sessão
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

## Segurança

- Senhas guardadas apenas como **hash** (Werkzeug), nunca em texto puro.
- Consultas ao banco com parâmetros (sem SQL montado por texto).
- Login com a mesma mensagem para CPF inexistente e senha errada, para não revelar quem tem conta.
- Cookie de sessão `HttpOnly` (o JavaScript não lê) e `SameSite=Lax` (outros sites não o enviam em POSTs).
- O servidor escuta só em `127.0.0.1`: o site fica acessível apenas no próprio computador.

## Imagens

As fotos da clínica são **provisórias**, tiradas do Wikimedia Commons sob licenças livres (autores e licenças em [`img/CREDITOS-IMAGENS.txt`](img/CREDITOS-IMAGENS.txt)). As fotos das profissionais são quadros temporários. Para trocar, substitua os arquivos em `img/` mantendo os mesmos nomes.

## Próximos passos

- Fotos reais da clínica e das profissionais.
- Área do cliente (agendamentos, dados do perfil).
- Ajuste do topo para telas de celular com o usuário conectado.
