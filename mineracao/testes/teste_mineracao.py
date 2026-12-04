"""Teste de ponta a ponta com Biblioteca SIMULADA (não acessa o Facebook).
python mineracao/testes/teste_mineracao.py"""
import json, os, shutil, sys, tempfile, time
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "mineracao"))
import extrator, biblioteca, agrupar

AGORA = int(time.time())
def ad(i, page, link, dias, coll=1, body=None, fmt="VIDEO"):
    return {"ad_archive_id": str(1000 + i), "collation_count": coll, "collation_id": str(i), "page_id": str(page[0]),
            "page_name": page[1], "is_active": True, "start_date": AGORA - dias * 86400, "end_date": None,
            "publisher_platform": ["FACEBOOK", "INSTAGRAM"],
            "snapshot": {"body": {"text": body or f"Texto do anúncio {i}"}, "title": f"Título {i}",
                         "link_url": link, "cta_text": "Saiba mais", "display_format": fmt,
                         "page_profile_uri": f"https://facebook.com/{page[0]}",
                         "images": [], "videos": [{"video_hd_url": f"https://video/{i}.mp4", "video_preview_image_url": f"https://img/{i}.jpg"}],
                         "cards": []}}

P1, P2, P3 = (111, "Receitas da Vó"), (222, "Cozinha Fit"), (333, "Loja Aleatória")
LINK_A = "https://l.facebook.com/l.php?u=https%3A%2F%2Fwww.receitasfit.com.br%2Foferta%2F%3Futm_source%3Dfb"
ads = [ad(i, P1 if i % 2 else P2, LINK_A, 30 + i, coll=3, body="Mais de 500 receitas por apenas R$27" if i < 6 else None) for i in range(20)]
ads += [ad(100 + i, P3, "https://lojaqualquer.com/produto?x=1", 2) for i in range(3)]
ads += [ad(200, P3, "https://wa.me/5511999", 40, fmt="IMAGE")]

def edges(lst):
    return {"data": {"ad_library_main": {"search_results_connection": {"edges": [{"node": {"collated_results": lst}}]}}}}

# 1) testes unitários do extrator
assert extrator.chave_destino(LINK_A) == "receitasfit.com.br/oferta", extrator.chave_destino(LINK_A)
r = extrator.extrair_anuncios(extrator.carregar_json_tolerante("for (;;);" + json.dumps(edges(ads[:2]))))
assert len(r) == 2 and r[0]["dias_rodando"] == 30 and r[0]["variacoes"] == 3 and r[0]["tipo_midia"] == "VIDEO", r[0]
print("extrator OK")

# 2) ponta a ponta no navegador com rotas simuladas
tmp = Path(tempfile.mkdtemp())
biblioteca.DADOS = agrupar.DADOS = tmp / "dados"
biblioteca.ESTADO = tmp / "dados" / "estado.json"
html = f"""<html><body style="height:20000px"><h1>Biblioteca simulada</h1>
<script type="application/json">{json.dumps(edges(ads[:8]))}</script>
<script>let n=0;window.addEventListener('scroll',()=>{{if(n<2&&window.scrollY>500){{n++;fetch('/api/graphql/?p='+n,{{method:'POST'}});}}}});</script>
</body></html>"""
pages_gql = {1: edges(ads[8:16]), 2: edges(ads[16:])}
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH", "/opt/pw-browsers/chromium"))
    page = b.new_page()
    page.route("**/ads/library/**", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
    page.route("**/api/graphql/**", lambda r: r.fulfill(status=200, content_type="application/json",
        body="for (;;);" + json.dumps(pages_gql[int(r.request.url.split("p=")[1])])))
    caps = []
    page.on("response", lambda r: caps.append(r.text()) if "/api/graphql" in r.url and "ad_archive_id" in r.text() else None)
    biblioteca.pausa = lambda a=0, b=0: time.sleep(0.3)
    item = {"tipo": "termo", "termo": "por apenas", "pais": "BR", "idioma": "pt", "nivel": "prioridade_1"}
    res = biblioteca.minerar_busca(page, item, caps, 500)
    print("anúncios coletados no navegador:", len(res))
    assert len(res) == len(ads), len(res)
    biblioteca.salvar_brutos(item, res)
    # bloqueio
    page.route("**/checkpoint/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<p>Security check</p>"))
    page.goto("https://www.facebook.com/checkpoint/123")
    try:
        biblioteca.checar_bloqueio(page); raise SystemExit("deveria detectar bloqueio")
    except biblioteca.Bloqueio as e:
        print("bloqueio detectado OK:", e)
    b.close()

# 3) agrupamento + score
agrupar.RAIZ_SAIDA = tmp
import yaml
agrupar_main_raiz = agrupar.RAIZ
agrupar.RAIZ = tmp; (tmp / "config").mkdir(); shutil.copy(RAIZ / "config/config.yaml", tmp / "config/config.yaml"); (tmp / "mineracao").mkdir(exist_ok=True)
agrupar.main([])
out = json.loads(next((tmp / "mineracao").glob("biblioteca_*.json")).read_text())
top = out["ofertas"][0]
print("top oferta:", top["chave"], top["score_escala"], top["score_componentes"])
assert top["chave"] == "receitasfit.com.br/oferta" and top["passa_filtro"] and top["n_paginas"] == 2
assert any(o["tipo_destino"] == "whatsapp" for o in out["ofertas"])
cands = biblioteca.candidatos_bola_de_neve({"bola_de_neve": {"min_anuncios_para_expandir": 10}}, {"buscas": {}}, 3)
print("bola de neve:", [(c["termo"], c["pagina_nome"]) for c in cands])
assert {c["termo"] for c in cands} == {"111", "222"}
shutil.rmtree(tmp)
print("\nTODOS OS TESTES PASSARAM")
