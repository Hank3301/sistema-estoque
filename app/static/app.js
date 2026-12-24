// Dados carregados do servidor (SQLite) via template.
let produtos = (window.__ESTOQUE__ && Array.isArray(window.__ESTOQUE__.produtos))
  ? window.__ESTOQUE__.produtos.slice()
  : [];
let csrfToken = (window.__ESTOQUE__ && window.__ESTOQUE__.csrfToken) || '';
let editando = null;
let salvando = false;
let historicoProdutoId = null;
const $ = id => document.getElementById(id);
const esc = t => String(t).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
// Regra: zerado = 0; baixo = quantidade <= mínimo.
const situacao = p => p.qtd === 0 ? 'zerado' : p.qtd <= p.minimo ? 'baixo' : 'ok';
const nomes = {ok:'Em dia', baixo:'Estoque baixo', zerado:'Sem estoque'};

function desenhar() {
  const termo = $('busca').value.trim().toLowerCase(), filtro = $('filtro').value;
  const lista = produtos.filter(p => (p.nome + ' ' + p.sku).toLowerCase().includes(termo) && (!filtro || situacao(p) === filtro));
  $('linhas').innerHTML = lista.map(p => {
    const s = situacao(p), escala = Math.max(p.qtd, p.minimo * 2, 1);
    const saidaDesabilitada = p.qtd === 0 ? ' disabled title="Sem saldo disponível para saída"' : '';
    return `<tr data-id="${p.id}" class="${s}">
      <td>${esc(p.nome)}<small>${esc(p.sku)}</small></td><td>${esc(p.categoria)}</td>
      <td><div class="nivel" aria-hidden="true"><i style="width:${p.qtd / escala * 100}%"></i><b style="left:${p.minimo / escala * 100}%"></b></div>
        <span class="situacao">${nomes[s]}</span></td>
      <td><button class="btn" data-acao="saida" aria-label="Retirar 1"${saidaDesabilitada}>−</button>
        ${p.qtd} <button class="btn" data-acao="entrada" aria-label="Adicionar 1">+</button><small>mínimo ${p.minimo}</small></td>
      <td><button class="btn" data-acao="historico">Histórico</button> <button class="btn" data-acao="editar">Editar</button> <button class="btn" data-acao="excluir">Excluir</button></td></tr>`;
  }).join('') || '<tr><td colspan="5">Nenhum produto encontrado. Ajuste a busca ou cadastre um novo.</td></tr>';
  const criticos = produtos.filter(p => situacao(p) !== 'ok');
  $('total').textContent = produtos.length;
  $('unidades').textContent = produtos.reduce((n, p) => n + p.qtd, 0);
  $('baixos').textContent = criticos.filter(p => p.qtd).length;
  $('zerados').textContent = criticos.filter(p => !p.qtd).length;
  $('alertas').innerHTML = criticos.length ? '<strong>Repor:</strong> ' + criticos.map(p => `${esc(p.nome)} (${p.qtd} de ${p.minimo})`).join(', ') : '';
}

async function api(metodo, url, corpo) {
  const opcoes = {
    method: metodo,
    headers: {
      'Accept': 'application/json',
      'X-CSRF-Token': csrfToken
    }
  };
  if (corpo !== undefined) {
    opcoes.headers['Content-Type'] = 'application/json';
    opcoes.body = JSON.stringify(corpo);
  }
  const resp = await fetch(url, opcoes);
  let dados = null;
  try { dados = await resp.json(); } catch (e) { dados = null; }
  if (!resp.ok || !dados || dados.ok === false) {
    const msg = (dados && dados.erro) || 'Não foi possível concluir a operação. Tente novamente.';
    throw new Error(msg);
  }
  if (Array.isArray(dados.produtos)) produtos = dados.produtos;
  return dados;
}

async function carregarHistorico(produtoId = null) {
  historicoProdutoId = produtoId;
  const secao = $('historico-secao');
  const status = $('historico-status');
  const titulo = $('historico-titulo');
  secao.hidden = false;
  status.textContent = 'Carregando histórico...';
  $('linhas-historico').innerHTML = '';
  try {
    const url = produtoId ? `/api/produtos/${produtoId}/movimentacoes` : '/api/movimentacoes';
    const resp = await fetch(url, { headers: { 'Accept': 'application/json' } });
    let dados = null;
    try { dados = await resp.json(); } catch (e) { dados = null; }
    if (!resp.ok || !dados || dados.ok === false) {
      throw new Error((dados && dados.erro) || 'Não foi possível carregar o histórico.');
    }
    const movs = Array.isArray(dados.movimentacoes) ? dados.movimentacoes : [];
    if (produtoId) {
      const p = produtos.find(x => x.id === produtoId);
      titulo.textContent = p ? `Histórico: ${p.nome} (${p.sku})` : `Histórico do produto #${produtoId}`;
    } else {
      titulo.textContent = 'Histórico de movimentações (geral)';
    }
    status.textContent = movs.length ? `${movs.length} movimentação(ões) encontrada(s).` : 'Nenhuma movimentação registrada.';
    $('linhas-historico').innerHTML = movs.map(m => {
      const tipoLabel = m.tipo === 'entrada' ? 'Entrada' : 'Saída';
      const classe = m.tipo === 'entrada' ? 'mov-entrada' : 'mov-saida';
      return `<tr class="${classe}">
        <td>${esc(m.criado_em)}</td>
        <td>${esc(m.produto_nome)}<small>${esc(m.produto_sku)}</small></td>
        <td>${tipoLabel}</td>
        <td>${m.quantidade}</td>
        <td>${m.saldo_resultante}</td>
      </tr>`;
    }).join('') || '<tr><td colspan="5">Nenhuma movimentação registrada.</td></tr>';
  } catch (err) {
    status.textContent = err.message || 'Não foi possível carregar o histórico.';
  }
}

async function atualizarHistoricoSeAberto() {
  const secao = $('historico-secao');
  if (secao && !secao.hidden) {
    await carregarHistorico(historicoProdutoId);
  }
}

function abrir(p) {
  editando = p?.id ?? null;
  $('form').reset();
  $('erro').textContent = '';
  $('titulo').textContent = p ? 'Editar produto' : 'Cadastrar produto';
  if (p) for (const c of ['nome','sku','categoria','qtd','minimo']) $('form').elements[c].value = p[c];
  $('modal').showModal();
}

$('form').onsubmit = async e => {
  e.preventDefault();
  if (salvando) return;
  const d = Object.fromEntries(new FormData(e.target));
  const payload = {
    nome: (d.nome || '').trim(),
    sku: (d.sku || '').trim(),
    categoria: (d.categoria || '').trim(),
    qtd: (d.qtd || '').trim(),
    minimo: (d.minimo || '').trim()
  };
  $('erro').textContent = '';
  salvando = true;
  try {
    if (editando) {
      await api('PUT', `/api/produtos/${editando}`, payload);
    } else {
      await api('POST', '/api/produtos', payload);
    }
    $('modal').close();
    desenhar();
  } catch (err) {
    $('erro').textContent = err.message || 'Não foi possível salvar o produto.';
  } finally {
    salvando = false;
  }
};

$('linhas').onclick = async e => {
  const acao = e.target.dataset.acao;
  if (!acao) return;
  const p = produtos.find(x => x.id === Number(e.target.closest('tr').dataset.id));
  if (!p) return;
  if (acao === 'editar') return abrir(p);
  if (acao === 'historico') {
    await carregarHistorico(p.id);
    $('historico-secao').scrollIntoView({ behavior: 'smooth', block: 'start' });
    return;
  }
  if (acao === 'entrada' || acao === 'saida') {
    if (e.target.disabled) return;
    e.target.disabled = true;
    try {
      await api('POST', `/api/produtos/${p.id}/movimentacoes`, { tipo: acao, quantidade: 1 });
      desenhar();
      await atualizarHistoricoSeAberto();
    } catch (err) {
      alert(err.message || 'Não foi possível registrar a movimentação.');
      desenhar();
    }
    return;
  }
  if (acao === 'excluir') {
    if (!confirm(`Excluir "${p.nome}"?`)) return;
    try {
      await api('DELETE', `/api/produtos/${p.id}`);
      desenhar();
      if (historicoProdutoId === p.id) {
        historicoProdutoId = null;
        $('historico-secao').hidden = true;
        $('linhas-historico').innerHTML = '';
        $('historico-status').textContent = '';
      } else {
        await atualizarHistoricoSeAberto();
      }
    } catch (err) {
      alert(err.message || 'Não foi possível excluir o produto.');
    }
  }
};

$('novo').onclick = () => abrir();
$('cancelar').onclick = () => $('modal').close();
$('busca').oninput = $('filtro').onchange = desenhar;
$('tema').onclick = () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('tema', t); } catch (e) {}
};
$('ver-historico').onclick = () => carregarHistorico(null);
$('historico-geral').onclick = () => carregarHistorico(null);
$('historico-fechar').onclick = () => {
  $('historico-secao').hidden = true;
  historicoProdutoId = null;
};
desenhar();
