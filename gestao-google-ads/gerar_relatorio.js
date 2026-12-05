#!/usr/bin/env node
// Gera o relatório semanal de tráfego pago (HTML + PDF) a partir de um JSON de dados.
// Uso: node gerar_relatorio.js <dados.json> [pasta_saida]
// O PDF sai como relatorio_<cliente>_<fim-do-periodo>.pdf

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const arq = process.argv[2];
if (!arq) {
  console.error('Uso: node gerar_relatorio.js <dados.json> [pasta_saida]');
  process.exit(1);
}
const d = JSON.parse(fs.readFileSync(arq, 'utf8'));
const saida = process.argv[3] || path.join(path.dirname(path.resolve(arq)), '..', 'relatorios');
fs.mkdirSync(saida, { recursive: true });

// ---------- formatação ----------
const brl = (v) => 'R$ ' + Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = (v) => Number(v).toLocaleString('pt-BR');
const pct = (v) => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
const dataBR = (iso) => { const [a, m, dd] = iso.split('-'); return `${dd}/${m}/${a}`; };
const diaMes = (iso) => { const [, m, dd] = iso.split('-'); return `${dd}/${m}`; };
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const fmt = { brl, num, pct };

// Cartões de métrica. "bom": sobe | desce | neutro (define a cor da seta)
const CARTOES = [
  { chave: 'investimento', rotulo: 'Investido no Google Ads', f: 'brl', bom: 'neutro' },
  { chave: 'cliques', rotulo: 'Cliques nos anúncios', f: 'num', bom: 'sobe' },
  { chave: 'cpc', rotulo: 'Custo por clique', f: 'brl', bom: 'desce' },
  { chave: 'ctr', rotulo: 'Quem viu e clicou', f: 'pct', bom: 'sobe' },
  { chave: 'visitas', rotulo: 'Visitas no site', f: 'num', bom: 'sobe' },
  { chave: 'vendas', rotulo: 'Vendas pagas na loja', f: 'num', bom: 'sobe' },
];

function cartao(c) {
  const m = d.metricas[c.chave];
  if (!m || m.atual === null || m.atual === undefined) return '';
  const f = fmt[c.f];
  let variacao = '';
  if (m.anterior !== undefined && m.anterior !== null && Number(m.anterior) !== 0) {
    const v = ((m.atual - m.anterior) / m.anterior) * 100;
    const r = Math.round(Math.abs(v));
    if (r > 0) {
      const sobe = v > 0;
      let cor = 'neutro';
      if (c.bom === 'sobe') cor = sobe ? 'bom' : 'ruim';
      if (c.bom === 'desce') cor = sobe ? 'ruim' : 'bom';
      variacao = `<span class="var ${cor}">${sobe ? '▲' : '▼'} ${r}%</span>`;
    }
  }
  const ant = m.anterior !== undefined && m.anterior !== null ? `semana anterior: ${f(m.anterior)} ${variacao}` : '';
  return `<div class="card kpi"><div class="rot">${c.rotulo}</div><div class="val">${f(m.atual)}</div><div class="ant">${ant}</div></div>`;
}

function grafico(dias) {
  if (!dias || !dias.length) return '';
  const W = 760, H = 250, top = 20, base = 210, esq = 40, dir = 40;
  const larg = (W - esq - dir) / dias.length;
  const maxInv = Math.max(...dias.map((x) => x.investimento)) * 1.1 || 1;
  const maxCli = Math.max(...dias.map((x) => x.cliques)) * 1.15 || 1;
  const yInv = (v) => base - (v / maxInv) * (base - top);
  const yCli = (v) => base - (v / maxCli) * (base - top);
  let barras = '', pts = [], rot = '';
  dias.forEach((x, i) => {
    const cx = esq + larg * i + larg / 2, bw = larg * 0.64;
    barras += `<rect x="${cx - bw / 2}" y="${yInv(x.investimento)}" width="${bw}" height="${base - yInv(x.investimento)}" rx="3" fill="#4a7ef0"><title>${diaMes(x.data)}: ${brl(x.investimento)}</title></rect>`;
    pts.push([cx, yCli(x.cliques), x]);
    rot += `<text x="${cx}" y="${base + 24}" text-anchor="middle" class="eixo">${diaMes(x.data)}</text>`;
  });
  const linha = `<polyline points="${pts.map((p) => p[0] + ',' + p[1]).join(' ')}" fill="none" stroke="#f39c12" stroke-width="3"/>`;
  const bolas = pts.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="5" fill="#f39c12"><title>${diaMes(p[2].data)}: ${p[2].cliques} cliques</title></circle>`).join('');
  return `<div class="card"><h2>Dia a dia</h2>
  <svg viewBox="0 0 ${W} ${H}" width="100%">${barras}${linha}${bolas}${rot}</svg>
  <div class="leg"><span><i style="background:#4a7ef0"></i>Investimento</span><span><i style="background:#f39c12"></i>Cliques</span></div></div>`;
}

function campanhas(lista) {
  if (!lista || !lista.length) return '';
  const linhas = lista.map((c) => `<tr><td>${esc(c.nome)}</td><td class="c">${esc(c.canal || 'Google')}</td><td class="n">${brl(c.investimento)}</td><td class="n">${num(c.cliques)}</td><td class="n">${brl(c.custo_res)}</td></tr>`).join('');
  return `<div class="card"><h2>Campanhas</h2><table><thead><tr><th>Campanha</th><th class="c">Canal</th><th class="n">Investimento</th><th class="n">Cliques</th><th class="n">Custo/res.</th></tr></thead><tbody>${linhas}</tbody></table></div>`;
}

function conferencia(c) {
  if (!c) return '';
  return `<div class="card"><h2>Conferência com a loja</h2>
  <div class="conf"><div><div class="rot">Medidas nos anúncios</div><div class="big">${num(c.medidas_anuncios)}</div></div>
  <div><div class="rot">Vendas reais no período</div><div class="big">${num(c.vendas_reais)}</div></div></div>
  ${c.detalhe ? `<p class="det">${esc(c.detalhe)}</p>` : ''}</div>`;
}

const lista = (itens) => `<ul>${(itens || []).map((i) => `<li>${esc(i)}</li>`).join('')}</ul>`;

const html = `<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Relatório semanal · ${esc(d.cliente)}</title>
<style>
*{box-sizing:border-box}
body{font-family:Inter,"Segoe UI",Arial,sans-serif;color:#1d1d1f;margin:0;padding:36px 34px;font-size:14px;background:#fff}
.tag{color:#2f6fe4;font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase}
h1{font-size:30px;margin:6px 0 4px}
.per{color:#6b6b72;font-size:14px;margin-bottom:24px}
.card{border:1px solid #e6e6ea;border-radius:12px;padding:20px 22px;margin-bottom:16px;break-inside:avoid}
.resumo{font-size:15.5px;line-height:1.65}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:16px}
.grid .card{margin:0}
.kpi .rot,.conf .rot{color:#55555c;font-size:13px}
.kpi .val{font-size:24px;font-weight:700;margin:8px 0 8px}
.kpi .ant{color:#6b6b72;font-size:12px;line-height:1.5}
.var{font-weight:600;white-space:nowrap}.bom{color:#1a8a3a}.ruim{color:#c62828}.neutro{color:#55555c}
h2{font-size:17px;margin:0 0 14px}
.eixo{font-size:12px;fill:#55555c}
.leg{display:flex;gap:30px;font-size:13px;color:#444;margin:6px 0 0 20px}
.leg i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{font-size:11.5px;color:#6b6b72;font-weight:500;text-transform:uppercase;letter-spacing:.04em;text-align:left;padding:8px 10px;border-bottom:1px solid #e0e0e4}
td{padding:12px 10px;border-bottom:1px solid #ececf0}
.n{text-align:right}.c{text-align:center}
.conf{display:flex;gap:30px}.big{font-size:22px;font-weight:700;margin-top:6px}
.det{color:#444;line-height:1.6;margin:10px 0 0}
.duas{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.duas .card{margin:0}
ul{margin:0;padding-left:20px;line-height:1.6}li{margin-bottom:6px}
.rod{text-align:center;color:#6b6b72;font-size:12.5px;margin-top:22px}
.quebra{break-before:page}
</style></head><body>
<div class="tag">Relatório semanal de tráfego pago</div>
<h1>${esc(d.cliente)}</h1>
<div class="per">${dataBR(d.periodo.inicio)} a ${dataBR(d.periodo.fim)}</div>
<div class="card resumo">${esc(d.resumo)}</div>
<div class="grid">${CARTOES.map(cartao).join('')}</div>
${grafico(d.dia_a_dia)}
<div class="quebra"></div>
${campanhas(d.campanhas)}
${conferencia(d.conferencia)}
<div class="duas quebra"><div class="card"><h2>Destaques da semana</h2>${lista(d.destaques)}</div>
<div class="card"><h2>Próximos passos</h2>${lista(d.proximos_passos)}</div></div>
<div class="rod">Preparado por ${esc(d.preparado_por)} · gerado em ${dataBR(d.gerado_em)}</div>
</body></html>`;

const slug = d.cliente.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const base = path.join(saida, `relatorio_${slug}_${d.periodo.fim}`);
fs.writeFileSync(base + '.html', html);

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.setContent(html, { waitUntil: 'load' });
  await p.pdf({ path: base + '.pdf', format: 'A4', printBackground: true, margin: { top: '0', bottom: '0', left: '0', right: '0' } });
  await b.close();
  console.log('Gerado:', base + '.pdf');
})();
