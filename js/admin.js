// ===== Painel da clínica (administração) =====
const telaLogin = document.getElementById('tela-login');
const telaPainel = document.getElementById('tela-painel');
const formAdmin = document.getElementById('form-admin');
const avisoAdmin = document.getElementById('aviso-admin');
const adminNome = document.getElementById('admin-nome');
const diaAgenda = document.getElementById('dia-agenda');
const tituloDia = document.getElementById('titulo-dia');
const corpoAgenda = document.getElementById('corpo-agenda');
const corpoCadastros = document.getElementById('corpo-cadastros');
const buscaCadastro = document.getElementById('busca-cadastro');

let cadastros = [];

// ===== Utilitários =====
const DIAS_SEMANA = ['domingo', 'segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado'];

function hojeISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function somarDias(iso, n) {
  const [a, m, d] = iso.split('-').map(Number);
  const data = new Date(a, m - 1, d + n);
  return `${data.getFullYear()}-${String(data.getMonth() + 1).padStart(2, '0')}-${String(data.getDate()).padStart(2, '0')}`;
}

function dataBR(iso) {
  if (!iso) return '';
  const [a, m, d] = iso.slice(0, 10).split('-');
  return `${d}/${m}/${a}` + (iso.length > 10 ? ' ' + iso.slice(11, 16) : '');
}

function hora(h) {
  return `${String(h).padStart(2, '0')}:00 – ${String(h + 1).padStart(2, '0')}:00`;
}

// Monta células só com textContent: nomes e e-mails vêm dos clientes e nunca viram HTML
function celula(texto, classe) {
  const td = document.createElement('td');
  td.textContent = texto ?? '';
  if (classe) td.className = classe;
  return td;
}

function linhaVazia(colunas, texto) {
  const tr = document.createElement('tr');
  const td = celula(texto, 'tabela__vazio');
  td.colSpan = colunas;
  tr.appendChild(td);
  return tr;
}

async function api(url, opcoes = {}) {
  const resposta = await fetch(url, opcoes);
  const corpo = await resposta.json().catch(() => ({}));
  if (resposta.status === 401 && !url.endsWith('/login')) mostrarLogin();
  return { ok: resposta.ok, status: resposta.status, corpo };
}

function postar(url, dados = {}) {
  return api(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(dados),
  });
}

// ===== Telas =====
function mostrarLogin() {
  telaPainel.hidden = true;
  telaLogin.hidden = false;
}

function mostrarPainel(usuario) {
  adminNome.textContent = usuario;
  telaLogin.hidden = true;
  telaPainel.hidden = false;
  if (!diaAgenda.value) diaAgenda.value = hojeISO();
  carregarTudo();
}

async function iniciar() {
  const { corpo } = await api('/api/admin/sessao');
  if (corpo.logado) mostrarPainel(corpo.usuario);
  else mostrarLogin();
}

formAdmin.addEventListener('submit', async (e) => {
  e.preventDefault();
  avisoAdmin.textContent = '';
  const botao = formAdmin.querySelector('button[type="submit"]');
  botao.disabled = true;
  try {
    const dados = Object.fromEntries(new FormData(formAdmin));
    const { ok, corpo } = await postar('/api/admin/login', dados);
    if (!ok) {
      avisoAdmin.textContent = corpo.erro || 'Não foi possível entrar.';
      return;
    }
    formAdmin.reset();
    iniciar();
  } catch (erro) {
    avisoAdmin.textContent = 'Não foi possível conectar ao servidor.';
  } finally {
    botao.disabled = false;
  }
});

document.getElementById('sair-admin').addEventListener('click', async () => {
  await postar('/api/admin/logout');
  mostrarLogin();
});

// ===== Dados =====
function carregarTudo() {
  carregarResumo();
  carregarAgenda();
  carregarCadastros();
}

async function carregarResumo() {
  const { ok, corpo } = await api('/api/admin/resumo');
  if (!ok) return;
  document.getElementById('n-hoje').textContent = corpo.agendamentos_hoje;
  document.getElementById('n-semana').textContent = corpo.agendamentos_7_dias;
  document.getElementById('n-cadastros').textContent = corpo.cadastros;
  document.getElementById('n-novos').textContent = corpo.cadastros_7_dias;
}

async function carregarAgenda() {
  const dia = diaAgenda.value || hojeISO();
  const [a, m, d] = dia.split('-').map(Number);
  tituloDia.textContent = `${DIAS_SEMANA[new Date(a, m - 1, d).getDay()]}, ${dataBR(dia)}`;

  const { ok, corpo } = await api('/api/admin/agenda?data=' + encodeURIComponent(dia));
  if (!ok) {
    corpoAgenda.replaceChildren(linhaVazia(5, corpo.erro || 'Não foi possível carregar a agenda.'));
    return;
  }
  if (!corpo.horarios.length) {
    corpoAgenda.replaceChildren(linhaVazia(5, 'Clínica fechada neste dia.'));
    return;
  }

  const linhas = corpo.horarios.map((h) => {
    const tr = document.createElement('tr');
    tr.appendChild(celula(hora(h.hora), 'tabela__hora'));
    const ag = h.agendamento;
    if (!ag) {
      tr.className = 'tabela__livre';
      const livre = celula('Livre');
      livre.colSpan = 4;
      tr.appendChild(livre);
      return tr;
    }
    tr.appendChild(celula(ag.cliente, 'tabela__destaque'));
    tr.appendChild(celula(ag.procedimento));
    tr.appendChild(celula(`${ag.email} · CPF ${ag.cpf}`));
    const acao = document.createElement('td');
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'link-botao';
    cancelar.textContent = 'Cancelar';
    cancelar.addEventListener('click', async () => {
      if (!confirm(`Cancelar o horário das ${hora(h.hora)} de ${ag.cliente}?`)) return;
      cancelar.disabled = true;
      await postar(`/api/admin/agendamentos/${ag.id}/cancelar`);
      carregarResumo();
      carregarAgenda();
      carregarCadastros();
    });
    acao.appendChild(cancelar);
    tr.appendChild(acao);
    return tr;
  });
  corpoAgenda.replaceChildren(...linhas);
}

async function carregarCadastros() {
  const { ok, corpo } = await api('/api/admin/cadastros');
  if (!ok) return;
  cadastros = corpo.cadastros;
  desenharCadastros();
}

function desenharCadastros() {
  const termo = buscaCadastro.value.trim().toLowerCase();
  const filtrados = cadastros.filter(
    (c) => !termo || c.nome.toLowerCase().includes(termo) || c.email.toLowerCase().includes(termo)
  );
  if (!filtrados.length) {
    corpoCadastros.replaceChildren(linhaVazia(6, termo ? 'Nenhum cadastro encontrado.' : 'Nenhum cadastro ainda.'));
    return;
  }
  corpoCadastros.replaceChildren(
    ...filtrados.map((c) => {
      const tr = document.createElement('tr');
      tr.appendChild(celula(c.nome, 'tabela__destaque'));
      tr.appendChild(celula(c.email));
      tr.appendChild(celula(c.cpf));
      tr.appendChild(celula(dataBR(c.nascimento)));
      tr.appendChild(celula(dataBR(c.criado_em)));
      tr.appendChild(celula(String(c.agendamentos)));
      return tr;
    })
  );
}

// ===== Controles =====
diaAgenda.addEventListener('change', carregarAgenda);
document.getElementById('dia-anterior').addEventListener('click', () => {
  diaAgenda.value = somarDias(diaAgenda.value || hojeISO(), -1);
  carregarAgenda();
});
document.getElementById('dia-seguinte').addEventListener('click', () => {
  diaAgenda.value = somarDias(diaAgenda.value || hojeISO(), 1);
  carregarAgenda();
});
document.getElementById('dia-hoje').addEventListener('click', () => {
  diaAgenda.value = hojeISO();
  carregarAgenda();
});
document.getElementById('atualizar').addEventListener('click', carregarTudo);
buscaCadastro.addEventListener('input', desenharCadastros);

iniciar();
