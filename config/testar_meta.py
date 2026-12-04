"""Fase 0: testa o token da Meta e lista contas de anúncio, páginas e pixels."""
import os, sys, requests, yaml
from dotenv import load_dotenv
load_dotenv()
cfg = yaml.safe_load(open("config/config.yaml"))
V = cfg["meta_ads"].get("api_version", "v23.0")
# Na nuvem o proxy injeta o token real no header; localmente use o .env
TOKEN = os.getenv("META_ACCESS_TOKEN") or "proxy-injected"
G = f"https://graph.facebook.com/{V}"
def get(path, **p):
    r = requests.get(f"{G}/{path}", params=p, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=30)
    d = r.json()
    if "error" in d: sys.exit(f"Erro API em {path}: {d['error'].get('message')}")
    return d
me = get("me", fields="id,name"); print("Usuário:", me["name"], me["id"])
perms = get("me/permissions")["data"]
print("Permissões:", ", ".join(x["permission"] for x in perms if x["status"]=="granted"))
print("\nContas de anúncio:")
for a in get("me/adaccounts", fields="id,name,account_status,currency,timezone_name", limit=100)["data"]:
    print(f"  {a['id']}  {a['name']}  status={a['account_status']} {a['currency']} {a['timezone_name']}")
    for px in get(f"{a['id']}/adspixels", fields="id,name,last_fired_time").get("data", []):
        print(f"      pixel {px['id']}  {px['name']}  último disparo={px.get('last_fired_time')}")
print("\nPáginas:")
for p in get("me/accounts", fields="id,name", limit=100)["data"]:
    print(f"  {p['id']}  {p['name']}")
