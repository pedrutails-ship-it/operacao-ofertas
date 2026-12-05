#!/usr/bin/env python3
"""Puxa os dados da semana no Google Ads e monta o JSON do relatório semanal.

Uso:
    python coletor.py --conta <ID_DA_CONTA> --cliente "<Nome do cliente>" \
        --inicio 2026-12-03 --fim 2026-12-04

Saídas (na pasta do cliente, ex. gestao-google-ads/<cliente>/):
  dados/<fim>.json        base do relatório (resumo, destaques e próximos passos
                          ficam para a análise preencher; visitas e vendas vêm
                          do GA4/Nuvemshop)
  analise/<fim>/*.csv     termos de pesquisa (30 dias), anúncios, palavras-chave,
                          conversões e orçamento da conta, para a análise

Só lê dados. Não altera nada na conta.
"""
import argparse
import csv
import json
import os
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def slug(txt: str) -> str:
    t = unicodedata.normalize("NFD", txt.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return "-".join("".join(c if c.isalnum() else " " for c in t).split())


def consultar(client, conta, gaql):
    svc = client.get_service("GoogleAdsService")
    linhas = []
    for lote in svc.search_stream(customer_id=conta, query=gaql):
        linhas.extend(lote.results)
    return linhas


def reais(micros) -> float:
    return round((micros or 0) / 1_000_000, 2)


def salvar_csv(caminho: Path, cabecalho, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--conta", required=True, help="ID da conta do cliente (com ou sem traços)")
    ap.add_argument("--cliente", required=True)
    ap.add_argument("--inicio", required=True, help="AAAA-MM-DD")
    ap.add_argument("--fim", required=True, help="AAAA-MM-DD")
    ap.add_argument("--config", default=str(AQUI / "google-ads.yaml"))
    ap.add_argument("--anterior", help="JSON da semana anterior (padrão: o mais recente em dados/)")
    a = ap.parse_args()

    conta = "".join(c for c in a.conta if c.isdigit())
    pasta = RAIZ / slug(a.cliente)
    periodo = f"segments.date BETWEEN '{a.inicio}' AND '{a.fim}'"
    ini30 = (date.fromisoformat(a.fim) - timedelta(days=29)).isoformat()
    periodo30 = f"segments.date BETWEEN '{ini30}' AND '{a.fim}'"

    # Na nuvem do Claude, as credenciais vêm das variáveis GOOGLE_ADS_* do ambiente;
    # no computador, do google-ads.yaml gerado pelo autorizar.py.
    if Path(a.config).exists():
        client = GoogleAdsClient.load_from_storage(a.config)
    elif os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN"):
        os.environ.setdefault("GOOGLE_ADS_USE_PROTO_PLUS", "True")
        client = GoogleAdsClient.load_from_env()
    else:
        sys.exit("Sem credenciais: crie o google-ads.yaml ou defina as variáveis GOOGLE_ADS_*.")

    try:
        # Grupos de anúncios (no relatório, a tabela "Campanhas")
        grupos = consultar(client, conta, f"""
            SELECT campaign.name, ad_group.name, metrics.impressions, metrics.clicks,
                   metrics.cost_micros, metrics.conversions, metrics.conversions_value
            FROM ad_group
            WHERE {periodo} AND campaign.status != 'REMOVED' AND ad_group.status != 'REMOVED'""")

        dias = consultar(client, conta, f"""
            SELECT segments.date, metrics.cost_micros, metrics.clicks, metrics.impressions
            FROM customer WHERE {periodo}""")

        termos = consultar(client, conta, f"""
            SELECT search_term_view.search_term, search_term_view.status, campaign.name,
                   ad_group.name, metrics.impressions, metrics.clicks, metrics.cost_micros,
                   metrics.conversions
            FROM search_term_view WHERE {periodo30}
            ORDER BY metrics.cost_micros DESC""")

        anuncios = consultar(client, conta, f"""
            SELECT ad_group.name, ad_group_ad.ad.id, ad_group_ad.status,
                   ad_group_ad.ad.responsive_search_ad.headlines, metrics.impressions,
                   metrics.clicks, metrics.ctr, metrics.cost_micros, metrics.conversions
            FROM ad_group_ad WHERE {periodo} AND ad_group_ad.status != 'REMOVED'""")

        palavras = consultar(client, conta, f"""
            SELECT ad_group.name, ad_group_criterion.keyword.text,
                   ad_group_criterion.keyword.match_type, ad_group_criterion.status,
                   ad_group_criterion.quality_info.quality_score, metrics.impressions,
                   metrics.clicks, metrics.cost_micros, metrics.conversions
            FROM keyword_view WHERE {periodo30}""")

        conversoes = consultar(client, conta, """
            SELECT conversion_action.name, conversion_action.status, conversion_action.type,
                   conversion_action.category, conversion_action.primary_for_goal
            FROM conversion_action""")
    except GoogleAdsException as ex:
        for e in ex.failure.errors:
            print("Erro da API:", e.message, file=sys.stderr)
        sys.exit(1)

    # Orçamento da conta (pode não existir em conta pré-paga)
    orcamento = []
    try:
        orcamento = consultar(client, conta, """
            SELECT account_budget.name, account_budget.status,
                   account_budget.approved_spending_limit_micros,
                   account_budget.amount_served_micros,
                   account_budget.approved_start_date_time, account_budget.approved_end_date_time
            FROM account_budget""")
    except GoogleAdsException:
        pass

    # ---------- totais e tabela de grupos ----------
    tab = []
    imp = cli = 0
    custo = conv = 0.0
    for r in grupos:
        m = r.metrics
        imp += m.impressions
        cli += m.clicks
        custo += reais(m.cost_micros)
        conv += m.conversions
        if m.impressions or m.clicks or m.cost_micros:
            tab.append({
                "nome": r.ad_group.name,
                "canal": "Google",
                "investimento": reais(m.cost_micros),
                "cliques": m.clicks,
                "custo_res": round(reais(m.cost_micros) / m.clicks, 2) if m.clicks else 0,
                "_impressoes": m.impressions,
                "_ctr": round(100 * m.clicks / m.impressions, 1) if m.impressions else 0,
                "_conversoes": round(m.conversions, 2),
                "_campanha": r.campaign.name,
            })
    tab.sort(key=lambda x: -x["investimento"])
    custo = round(custo, 2)

    atual = {
        "investimento": custo,
        "cliques": cli,
        "cpc": round(custo / cli, 2) if cli else 0,
        "ctr": round(100 * cli / imp, 1) if imp else 0,
    }

    # Semana anterior para comparação
    ant_arq = Path(a.anterior) if a.anterior else None
    if not ant_arq:
        candidatos = sorted(p for p in (pasta / "dados").glob("*.json") if p.stem < a.fim)
        ant_arq = candidatos[-1] if candidatos else None
    ant = json.loads(ant_arq.read_text(encoding="utf-8"))["metricas"] if ant_arq else {}

    metricas = {k: {"atual": v, "anterior": ant.get(k, {}).get("atual")} for k, v in atual.items()}
    for k in ("visitas", "vendas"):
        metricas[k] = {"atual": None, "anterior": ant.get(k, {}).get("atual")}

    dados = {
        "cliente": a.cliente,
        "periodo": {"inicio": a.inicio, "fim": a.fim},
        "resumo": "",
        "metricas": metricas,
        "dia_a_dia": [
            {"data": r.segments.date, "investimento": reais(r.metrics.cost_micros), "cliques": r.metrics.clicks}
            for r in sorted(dias, key=lambda r: r.segments.date)
        ],
        "campanhas": tab,
        "conferencia": {"medidas_anuncios": round(conv), "vendas_reais": None, "detalhe": ""},
        "destaques": [],
        "proximos_passos": [],
        "preparado_por": "",
        "gerado_em": date.today().isoformat(),
        "_pendente": "Preencher: resumo, visitas, vendas, conferência, destaques, próximos passos, preparado_por",
        "_comparacao_de": ant_arq.name if ant_arq else None,
        "_impressoes": imp,
    }
    saida = pasta / "dados" / f"{a.fim}.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- CSVs de análise ----------
    an = pasta / "analise" / a.fim
    salvar_csv(an / "termos_pesquisa_30d.csv",
               ["termo", "status", "campanha", "grupo", "impressoes", "cliques", "custo", "conversoes"],
               [[r.search_term_view.search_term, r.search_term_view.status.name, r.campaign.name,
                 r.ad_group.name, r.metrics.impressions, r.metrics.clicks,
                 reais(r.metrics.cost_micros), r.metrics.conversions] for r in termos])
    salvar_csv(an / "anuncios.csv",
               ["grupo", "id", "status", "titulos", "impressoes", "cliques", "ctr", "custo", "conversoes"],
               [[r.ad_group.name, r.ad_group_ad.ad.id, r.ad_group_ad.status.name,
                 " | ".join(h.text for h in r.ad_group_ad.ad.responsive_search_ad.headlines),
                 r.metrics.impressions, r.metrics.clicks, round(100 * r.metrics.ctr, 2),
                 reais(r.metrics.cost_micros), r.metrics.conversions] for r in anuncios])
    salvar_csv(an / "palavras_chave_30d.csv",
               ["grupo", "palavra", "correspondencia", "status", "indice_qualidade",
                "impressoes", "cliques", "custo", "conversoes"],
               [[r.ad_group.name, r.ad_group_criterion.keyword.text,
                 r.ad_group_criterion.keyword.match_type.name, r.ad_group_criterion.status.name,
                 r.ad_group_criterion.quality_info.quality_score or "", r.metrics.impressions,
                 r.metrics.clicks, reais(r.metrics.cost_micros), r.metrics.conversions] for r in palavras])
    salvar_csv(an / "conversoes.csv", ["nome", "status", "tipo", "categoria", "principal"],
               [[r.conversion_action.name, r.conversion_action.status.name,
                 r.conversion_action.type_.name, r.conversion_action.category.name,
                 r.conversion_action.primary_for_goal] for r in conversoes])
    salvar_csv(an / "orcamento_conta.csv",
               ["nome", "status", "limite_aprovado", "gasto", "inicio", "fim"],
               [[r.account_budget.name, r.account_budget.status.name,
                 reais(r.account_budget.approved_spending_limit_micros),
                 reais(r.account_budget.amount_served_micros),
                 r.account_budget.approved_start_date_time, r.account_budget.approved_end_date_time]
                for r in orcamento])

    print(f"Dados do relatório: {saida}")
    print(f"Análise: {an}")
    print(f"Investimento R$ {custo:.2f} | {cli} cliques | {imp} impressões | {conv:.0f} conversões medidas")


if __name__ == "__main__":
    main()
