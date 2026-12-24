// Dados de exemplo em memória; no projeto real virão do Flask/SQLite.
let produtos = [
  {id:1,nome:'Parafuso sextavado 8 mm',sku:'PAR-008',categoria:'Fixação',qtd:240,minimo:100},
  {id:2,nome:'Cimento CP II 50 kg',sku:'CIM-050',categoria:'Construção',qtd:12,minimo:20},
  {id:3,nome:'Fita isolante 20 m',sku:'FIT-020',categoria:'Elétrica',qtd:0,minimo:15},
  {id:4,nome:'Lâmpada LED 9 W',sku:'LAM-009',categoria:'Elétrica',qtd:58,minimo:30}
];
let editando = null;
const $ = id => document.getElementById(id);
const esc = t => String(t).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
// Regra: zerado = 0; baixo = quantidade <= mínimo.
const situacao = p => p.qtd === 0 ? 'zerado' : p.qtd <= p.minimo ? 'baixo' : 'ok';
const nomes = {ok:'Em dia', baixo:'Estoque baixo', zerado:'Sem estoque'};

function desenhar() {
  const termo = $('busca').value.toLowerCase(), filtro = $('filtro').value;
  const lista = produtos.filter(p => (p.nome + ' ' + p.sku).toLowerCase().includes(termo) && (!filtro || situacao(p) === filtro));
  $('linhas').innerHTML = lista.map(p => {
    const s = situacao(p), escala = Math.max(p.qtd, p.minimo * 2, 1);
    return `<tr data-id="${p.id}" class="${s}">
      <td>${esc(p.nome)}<small>${esc(p.sku)}</small></td><td>${esc(p.categoria)}</td>
      <td><div class="nivel" aria-hidden="true"><i style="width:${p.qtd / escala * 100}%"></i><b style="left:${p.minimo / escala * 100}%"></b></div>
        <span class="situacao">${nomes[s]}</span></td>
      <td><button class="btn" data-acao="saida" aria-label="Retirar 1" ${p.qtd ? '' : 'disabled'}>−</button>
        ${p.qtd} <button class="btn" data-acao="entrada" aria-label="Adicionar 1">+</button><small>mínimo ${p.minimo}</small></td>
      <td><button class="btn" data-acao="editar">Editar</button> <button class="btn" data-acao="excluir">Excluir</button></td></tr>`;
  }).join('') || '<tr><td colspan="5">Nenhum produto encontrado. Ajuste a busca ou cadastre um novo.</td></tr>';
  const criticos = produtos.filter(p => situacao(p) !== 'ok');
  $('total').textContent = produtos.length;
  $('unidades').textContent = produtos.reduce((n, p) => n + p.qtd, 0);
  $('baixos').textContent = criticos.filter(p => p.qtd).length;
  $('zerados').textContent = criticos.filter(p => !p.qtd).length;
  $('alertas').innerHTML = criticos.length ? '<strong>Repor:</strong> ' + criticos.map(p => `${esc(p.nome)} (${p.qtd} de ${p.minimo})`).join(', ') : '';
}

function abrir(p) {
  editando = p?.id ?? null;
  $('form').reset();
  $('erro').textContent = '';
  $('titulo').textContent = p ? 'Editar produto' : 'Cadastrar produto';
  if (p) for (const c of ['nome','sku','categoria','qtd','minimo']) $('form').elements[c].value = p[c];
  $('modal').showModal();
}

$('form').onsubmit = e => {
  const d = Object.fromEntries(new FormData(e.target));
  for (const c in d) d[c] = d[c].trim();
  d.qtd = Number(d.qtd); d.minimo = Number(d.minimo);
  if (produtos.some(p => p.id !== editando && p.sku.toLowerCase() === d.sku.toLowerCase())) {
    e.preventDefault(); $('erro').textContent = 'Já existe um produto com esse código.'; return;
  }
  if (editando) Object.assign(produtos.find(p => p.id === editando), d);
  else produtos.push({id: Date.now(), ...d});
  desenhar();
};
$('linhas').onclick = e => {
  const acao = e.target.dataset.acao;
  if (!acao) return;
  const p = produtos.find(x => x.id === Number(e.target.closest('tr').dataset.id));
  if (acao === 'editar') return abrir(p);
  if (acao === 'entrada') p.qtd++;
  if (acao === 'saida' && p.qtd) p.qtd--;
  if (acao === 'excluir' && confirm(`Excluir "${p.nome}"?`)) produtos = produtos.filter(x => x !== p);
  desenhar();
};
$('novo').onclick = () => abrir();
$('cancelar').onclick = () => $('modal').close();
$('busca').oninput = $('filtro').onchange = desenhar;
$('tema').onclick = () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('tema', t); } catch (e) {}
};
desenhar();
