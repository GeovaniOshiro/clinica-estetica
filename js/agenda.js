// ===== Agendamento de avaliação (cliente) =====
// Usa abrirModal() e avisoLogin, definidos em auth.js (carregado antes).

const botaoAgendar = document.getElementById('botao-agendar');
const modalAgenda = document.getElementById('modal-agenda');
const fecharAgenda = document.getElementById('fechar-agenda');
const formAgenda = document.getElementById('form-agenda');
const campoProcedimento = document.getElementById('agenda-procedimento');
const campoData = document.getElementById('agenda-data');
const gradeHorarios = document.getElementById('agenda-horarios');
const avisoAgenda = document.getElementById('aviso-agenda');
const listaMeusHorarios = document.getElementById('lista-meus-horarios');

let horaEscolhida = null;
let agendarDepoisDoLogin = false;
let opcoesCarregadas = false;

// ===== Formatação =====
const NOMES_DIAS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];

function formatarHora(h) {
  return String(h).padStart(2, '0') + ':00';
}

function formatarData(iso) {
  const [ano, mes, dia] = iso.split('-').map(Number);
  const d = new Date(ano, mes - 1, dia);
  return `${NOMES_DIAS[d.getDay()]}, ${String(dia).padStart(2, '0')}/${String(mes).padStart(2, '0')}/${ano}`;
}

// Cria um elemento com texto seguro (nunca interpreta HTML vindo do servidor)
function criar(tag, classe, texto) {
  const el = document.createElement(tag);
  if (classe) el.className = classe;
  if (texto !== undefined) el.textContent = texto;
  return el;
}

function mostrarAviso(texto, sucesso = false) {
  avisoAgenda.textContent = texto;
  avisoAgenda.classList.toggle('sucesso', sucesso);
}

// ===== Abrir / fechar =====
async function clienteConectado() {
  try {
    const resposta = await fetch('/api/sessao');
    return (await resposta.json()).logado;
  } catch (erro) {
    return false;
  }
}

async function abrirAgenda() {
  if (!(await clienteConectado())) {
    agendarDepoisDoLogin = true;
    abrirModal('login');
    avisoLogin.textContent = 'Entre na sua conta (ou crie uma) para agendar.';
    return;
  }
  agendarDepoisDoLogin = false;
  mostrarAviso('');
  modalAgenda.hidden = false;
  document.body.style.overflow = 'hidden';
  await carregarOpcoes();
  carregarMeusHorarios();
  if (campoData.value) carregarHorarios();
}

function fecharModalAgenda() {
  modalAgenda.hidden = true;
  document.body.style.overflow = '';
}

botaoAgendar.addEventListener('click', (e) => {
  e.preventDefault();
  abrirAgenda();
});
fecharAgenda.addEventListener('click', fecharModalAgenda);
modalAgenda.addEventListener('click', (e) => {
  if (e.target === modalAgenda) fecharModalAgenda();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !modalAgenda.hidden) fecharModalAgenda();
});

// Quem clicou em "Agende" sem estar logado volta para a agenda depois de entrar
document.addEventListener('cliente-entrou', () => {
  if (agendarDepoisDoLogin) abrirAgenda();
});
document.addEventListener('cliente-saiu', fecharModalAgenda);

// ===== Dados do servidor =====
async function carregarOpcoes() {
  if (opcoesCarregadas) return;
  const resposta = await fetch('/api/agenda/opcoes');
  const opcoes = await resposta.json();
  opcoes.procedimentos.forEach((p) => {
    const opcao = criar('option', '', p.nome);
    opcao.value = p.valor;
    campoProcedimento.appendChild(opcao);
  });
  campoData.min = opcoes.data_minima;
  campoData.max = opcoes.data_maxima;
  opcoesCarregadas = true;
}

async function carregarHorarios() {
  horaEscolhida = null;
  gradeHorarios.replaceChildren(criar('p', 'horarios__vazio', 'Carregando horários...'));

  try {
    const resposta = await fetch('/api/horarios?data=' + encodeURIComponent(campoData.value));
    const corpo = await resposta.json();

    if (!resposta.ok) {
      gradeHorarios.replaceChildren(criar('p', 'horarios__vazio', corpo.erro || 'Data inválida.'));
      return;
    }
    if (corpo.fechado) {
      gradeHorarios.replaceChildren(criar('p', 'horarios__vazio', 'A clínica não abre neste dia. Escolha outra data.'));
      return;
    }

    const botoes = corpo.horarios.map((h) => {
      const b = criar('button', 'horario', formatarHora(h.hora));
      b.type = 'button';
      b.disabled = !h.livre;
      b.title = h.livre ? 'Disponível' : 'Indisponível';
      b.addEventListener('click', () => {
        gradeHorarios.querySelectorAll('.horario').forEach((x) => x.classList.remove('horario--escolhido'));
        b.classList.add('horario--escolhido');
        horaEscolhida = h.hora;
        mostrarAviso('');
      });
      return b;
    });
    gradeHorarios.replaceChildren(...botoes);
    if (!corpo.horarios.some((h) => h.livre)) {
      gradeHorarios.appendChild(criar('p', 'horarios__vazio', 'Todos os horários deste dia estão ocupados.'));
    }
  } catch (erro) {
    gradeHorarios.replaceChildren(criar('p', 'horarios__vazio', 'Não foi possível carregar os horários.'));
  }
}

async function carregarMeusHorarios() {
  try {
    const resposta = await fetch('/api/agendamentos');
    const corpo = await resposta.json();
    const itens = (corpo.agendamentos || []).map((a) => {
      const li = criar('li', 'meus-horarios__item');
      li.appendChild(criar('span', '', `${formatarData(a.data)} às ${formatarHora(a.hora)} · ${a.procedimento}`));
      const cancelar = criar('button', 'link-botao', 'Cancelar');
      cancelar.type = 'button';
      cancelar.addEventListener('click', () => cancelarAgendamento(a, cancelar));
      li.appendChild(cancelar);
      return li;
    });
    listaMeusHorarios.replaceChildren(...(itens.length ? itens : [criar('li', 'meus-horarios__vazio', 'Nenhum horário marcado.')]));
  } catch (erro) {
    listaMeusHorarios.replaceChildren(criar('li', 'meus-horarios__vazio', 'Não foi possível carregar seus horários.'));
  }
}

async function cancelarAgendamento(agendamento, botao) {
  const texto = `Cancelar o horário de ${formatarData(agendamento.data)} às ${formatarHora(agendamento.hora)}?`;
  if (!confirm(texto)) return;
  botao.disabled = true;
  try {
    const { ok, corpo } = await enviarAoServidor(`/api/agendamentos/${agendamento.id}/cancelar`, {});
    mostrarAviso(ok ? corpo.mensagem : textoDeErro(corpo), ok);
  } catch (erro) {
    mostrarAviso('Não foi possível conectar ao servidor.');
  }
  carregarMeusHorarios();
  if (campoData.value) carregarHorarios();
}

campoData.addEventListener('change', () => {
  mostrarAviso('');
  if (campoData.value) carregarHorarios();
});

// ===== Confirmar =====
formAgenda.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (!campoProcedimento.value) return mostrarAviso('Escolha um procedimento.');
  if (!campoData.value) return mostrarAviso('Escolha um dia.');
  if (horaEscolhida === null) return mostrarAviso('Escolha um horário.');

  const botao = formAgenda.querySelector('button[type="submit"]');
  botao.disabled = true; // evita agendar duas vezes com clique duplo
  try {
    const { ok, corpo } = await enviarAoServidor('/api/agendamentos', {
      procedimento: campoProcedimento.value,
      data: campoData.value,
      hora: horaEscolhida,
    });
    if (ok) {
      const a = corpo.agendamento;
      mostrarAviso(`Agendamento confirmado: ${formatarData(a.data)} às ${formatarHora(a.hora)}.`, true);
    } else {
      mostrarAviso(textoDeErro(corpo));
    }
    carregarHorarios();
    carregarMeusHorarios();
  } catch (erro) {
    mostrarAviso('Não foi possível conectar ao servidor.');
  } finally {
    botao.disabled = false;
  }
});
