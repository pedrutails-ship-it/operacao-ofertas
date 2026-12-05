#!/usr/bin/env python3
"""Autoriza o acesso à API do Google Ads (roda uma vez, no seu computador).

Uso:
    python autorizar.py CAMINHO/client_secret.json

Abre o navegador para você entrar com o Google que acessa o Ads e grava
`google-ads.yaml` nesta pasta, com o refresh token. Esse arquivo é segredo:
fica fora do Git e nunca deve ser enviado no chat.
"""
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

ESCOPO = ["https://www.googleapis.com/auth/adwords"]
SAIDA = Path(__file__).with_name("google-ads.yaml")


def so_digitos(txt: str) -> str:
    return "".join(c for c in txt if c.isdigit())


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Uso: python autorizar.py CAMINHO/client_secret.json")
    segredo = Path(sys.argv[1]).expanduser()
    if not segredo.exists():
        sys.exit(f"Arquivo não encontrado: {segredo}")

    flow = InstalledAppFlow.from_client_secrets_file(str(segredo), scopes=ESCOPO)
    cred = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    if not cred.refresh_token:
        sys.exit("O Google não devolveu refresh token. Rode de novo e aceite todas as permissões.")

    token_dev = input("Developer token (Central de API do MCC): ").strip()
    mcc = so_digitos(input("ID da conta de administrador (MCC), ex. 123-456-7890: "))

    SAIDA.write_text(
        "\n".join(
            [
                f"developer_token: {token_dev}",
                f"client_id: {cred.client_id}",
                f"client_secret: {cred.client_secret}",
                f"refresh_token: {cred.refresh_token}",
                f"login_customer_id: {mcc}" if mcc else "# login_customer_id:",
                "use_proto_plus: True",
                "",
            ]
        ),
        encoding="utf-8",
    )
    try:
        SAIDA.chmod(0o600)
    except OSError:
        pass
    print(f"Pronto. Credenciais gravadas em {SAIDA}")


if __name__ == "__main__":
    main()
