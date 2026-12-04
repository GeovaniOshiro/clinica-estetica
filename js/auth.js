// ===== Elementos =====
const modal = document.getElementById('modal');
const abrirPerfil = document.getElementById('abrir-perfil');
const fecharModal = document.getElementById('fechar-modal');
const painelCadastro = document.getElementById('painel-cadastro');
const painelLogin = document.getElementById('painel-login');
const formCadastro = document.getElementById('form-cadastro');
const formLogin = document.getElementById('form-login');
const cpfCadastro = document.getElementById('cadastro-cpf');
const cpfLogin = document.getElementById('login-cpf');
const nascimento = document.getElementById('cadastro-nascimento');
const avisoCadastro = document.getElementById('aviso-cadastro');
const avisoLogin = document.getElementById('aviso-login');
const usuarioLogado = document.getElementById('usuario-logado');
const nomeUsuario = document.getElementById('nome-usuario');
const botaoSair = document.getElementById('sair');

// Não permite data de nascimento no futuro
nascimento.max = new Date().toISOString().split('T')[0];

// ===== Abrir e fechar =====
function mostrarPainel(nome) {
  painelCadastro.hidden = nome !== 'cadastro';
  painelLogin.hidden = nome !== 'login';
  avisoCadastro.textContent = '';
  avisoLogin.textContent = '';
  avisoCadastro.classList.remove('sucesso');
  avisoLogin.classList.remove('sucesso');
}

function abrirModal(painel = 'cadastro') {
  mostrarPainel(painel);
  modal.hidden = false;
  document.body.style.overflow = 'hidden';
}

function fechar() {
  modal.hidden = true;
  document.body.style.overflow = '';
}

abrirPerfil.addEventListener('click', () => abrirModal('cadastro'));
fecharModal.addEventListener('click', fechar);

modal.addEventListener('click', (e) => {
  if (e.target === modal) fechar();
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !modal.hidden) fechar();
});

document.querySelectorAll('[data-ir]').forEach((botao) => {
  botao.addEventListener('click', () => mostrarPainel(botao.dataset.ir));
});

// ===== Máscara do CPF: 000.000.000-00 =====
function formatarCPF(valor) {
  const d = valor.replace(/\D/g, '').slice(0, 11);
  let saida = d.slice(0, 3);
  if (d.length > 3) saida += '.' + d.slice(3, 6);
  if (d.length > 6) saida += '.' + d.slice(6, 9);
  if (d.length > 9) saida += '-' + d.slice(9, 11);
  return saida;
}

[cpfCadastro, cpfLogin].forEach((campo) => {
  campo.addEventListener('input', () => {
    campo.value = formatarCPF(campo.value);
  });
});

// ===== Validação rápida do CPF no navegador (o servidor confere de novo) =====
function cpfValido(cpf) {
  const n = cpf.replace(/\D/g, '');
  if (n.length !== 11 || /^(\d)\1{10}$/.test(n)) return false;

  for (let t = 9; t < 11; t++) {
    let soma = 0;
    for (let i = 0; i < t; i++) {
      soma += Number(n[i]) * (t + 1 - i);
    }
    const digito = ((soma * 10) % 11) % 10;
    if (digito !== Number(n[t])) return false;
  }
  return true;
}

// ===== Envio ao back end =====
async function enviarAoServidor(url, dados) {
  const resposta = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(dados),
  });
  const corpo = await resposta.json().catch(() => ({}));
  return { ok: resposta.ok, corpo };
}

// Junta os erros do servidor (lista "erros" ou texto "erro") em uma frase
function textoDeErro(corpo) {
  if (corpo.erros) return corpo.erros.join(' ');
  return corpo.erro || 'Algo deu errado. Tente novamente.';
}

// ===== Cadastro =====
formCadastro.addEventListener('submit', async (e) => {
  e.preventDefault();
  avisoCadastro.textContent = '';

  if (!formCadastro.checkValidity()) {
    formCadastro.reportValidity();
    return;
  }
  if (!cpfValido(cpfCadastro.value)) {
    avisoCadastro.textContent = 'Informe um CPF válido.';
    return;
  }

  const botao = formCadastro.querySelector('button[type="submit"]');
  botao.disabled = true;

  try {
    const dados = Object.fromEntries(new FormData(formCadastro));
    const { ok, corpo } = await enviarAoServidor('/api/cadastro', dados);

    if (!ok) {
      avisoCadastro.textContent = textoDeErro(corpo);
      return;
    }

    // Conta criada: vai para o login com o CPF já preenchido
    const cpfCriado = cpfCadastro.value;
    formCadastro.reset();
    mostrarPainel('login');
    cpfLogin.value = cpfCriado;
    avisoLogin.classList.add('sucesso');
    avisoLogin.textContent = corpo.mensagem;
  } catch (erro) {
    avisoCadastro.textContent = 'Não foi possível conectar ao servidor.';
  } finally {
    botao.disabled = false;
  }
});

// ===== Login =====
formLogin.addEventListener('submit', async (e) => {
  e.preventDefault();
  avisoLogin.textContent = '';
  avisoLogin.classList.remove('sucesso');

  if (!formLogin.checkValidity()) {
    formLogin.reportValidity();
    return;
  }
  if (!cpfValido(cpfLogin.value)) {
    avisoLogin.textContent = 'Informe um CPF válido.';
    return;
  }

  const botao = formLogin.querySelector('button[type="submit"]');
  botao.disabled = true;

  try {
    const dados = Object.fromEntries(new FormData(formLogin));
    const { ok, corpo } = await enviarAoServidor('/api/login', dados);

    if (!ok) {
      avisoLogin.textContent = textoDeErro(corpo);
      return;
    }

    avisoLogin.classList.add('sucesso');
    avisoLogin.textContent = corpo.mensagem;
    mostrarConectado(corpo.nome);
    formLogin.reset();
    setTimeout(() => {
      fechar();
      // Avisa outras partes da página (ex.: agendamento pendente)
      document.dispatchEvent(new CustomEvent('cliente-entrou'));
    }, 1200);
  } catch (erro) {
    avisoLogin.textContent = 'Não foi possível conectar ao servidor.';
  } finally {
    botao.disabled = false;
  }
});

// ===== Sessão: mostra quem está conectado no topo =====
function primeiroNome(nome) {
  return (nome || '').trim().split(/\s+/)[0];
}

function mostrarConectado(nome) {
  nomeUsuario.textContent = primeiroNome(nome); // textContent: o nome nunca vira HTML
  usuarioLogado.hidden = false;
  abrirPerfil.hidden = true;
}

function mostrarVisitante() {
  nomeUsuario.textContent = '';
  usuarioLogado.hidden = true;
  abrirPerfil.hidden = false;
}

async function verificarSessao() {
  try {
    const resposta = await fetch('/api/sessao');
    const corpo = await resposta.json();
    if (corpo.logado) mostrarConectado(corpo.nome);
    else mostrarVisitante();
  } catch (erro) {
    mostrarVisitante();
  }
}

botaoSair.addEventListener('click', async () => {
  botaoSair.disabled = true;
  try {
    await fetch('/api/logout', { method: 'POST' });
    mostrarVisitante();
    document.dispatchEvent(new CustomEvent('cliente-saiu'));
  } catch (erro) {
    alert('Não foi possível sair. Verifique a conexão e tente de novo.');
  } finally {
    botaoSair.disabled = false;
  }
});

verificarSessao();
