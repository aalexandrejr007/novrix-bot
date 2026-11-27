"""Página de diagnóstico da ligação com a Meta (só para quem entra no painel).

Usa o token que já está no Render: o token nunca aparece na tela.
Mostra como o número está na Cloud API e quais apps recebem as mensagens da conta,
e tem um botão para inscrever o app Novrix Bot na conta do WhatsApp (subscribed_apps).
Também ativa um número só na API (pedir código por SMS, confirmar o código e registrar
com o PIN de 6 dígitos). Isso só funciona depois que o número foi apagado do app
WhatsApp Business no celular, e é feito por quem está logado, clicando aqui.
O PIN e o código nunca são guardados nem mostrados de volta.
"""
import requests
from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

CAMPOS_NUMERO = (
    "display_phone_number,verified_name,status,platform_type,is_on_biz_app,"
    "code_verification_status,name_status,quality_rating,throughput"
)


def _graph(metodo, caminho, dados=None, **params):
    cfg = settings.WHATSAPP
    if not cfg["TOKEN"]:
        return {"erro": "WHATSAPP_TOKEN não configurado no Render."}
    url = f"https://graph.facebook.com/{cfg['GRAPH_VERSION']}/{caminho}"
    try:
        r = requests.request(
            metodo, url, params=params, data=dados,
            headers={"Authorization": f"Bearer {cfg['TOKEN']}"}, timeout=15,
        )
        dados = r.json()
    except (requests.RequestException, ValueError) as e:
        return {"erro": f"Falha ao falar com a Meta: {type(e).__name__}"}
    return dados


def _so_digitos(v):
    return "".join(c for c in (v or "") if c.isdigit())


@staff_member_required(login_url="/painel/login/")
@require_http_methods(["GET", "POST"])
def conexao(request):
    waba = _so_digitos(request.GET.get("waba") or request.POST.get("waba"))
    numero = _so_digitos(request.GET.get("numero") or request.POST.get("numero")) or settings.WHATSAPP["PHONE_NUMBER_ID"]
    acao = None
    pedido = request.POST.get("acao") if request.method == "POST" else None
    if pedido == "inscrever" and waba:
        acao = _graph("POST", f"{waba}/subscribed_apps")
    elif pedido == "desativar" and numero:
        # Tira o número da API para ele poder voltar ao app WhatsApp Business do celular.
        acao = _graph("POST", f"{numero}/deregister")
    elif pedido in ("pedir_codigo", "confirmar_codigo", "registrar") and not settings.WHATSAPP.get("PERMITIR_REGISTRO"):
        acao = {"erro": "Ativação desligada: o número já está conectado com o app do celular."}
    elif pedido == "pedir_codigo" and numero:
        acao = _graph("POST", f"{numero}/request_code", code_method="SMS", language="pt_BR")
    elif pedido == "confirmar_codigo" and numero:
        codigo = _so_digitos(request.POST.get("codigo"))
        acao = _graph("POST", f"{numero}/verify_code", code=codigo) if len(codigo) == 6 else {"erro": "O código tem 6 números."}
    elif pedido == "registrar" and numero:
        pin = _so_digitos(request.POST.get("pin"))
        acao = (
            _graph("POST", f"{numero}/register", dados={"messaging_product": "whatsapp", "pin": pin})
            if len(pin) == 6 else {"erro": "O PIN tem 6 números."}
        )
    contexto = {
        "waba": waba,
        "numero": numero,
        "provider": settings.WHATSAPP.get("PROVIDER", "meta"),
        "permitir_registro": settings.WHATSAPP.get("PERMITIR_REGISTRO", False),
        "numero_configurado": settings.WHATSAPP["PHONE_NUMBER_ID"],
        "acao": acao,
        "info_numero": _graph("GET", numero, fields=CAMPOS_NUMERO) if numero else None,
        "apps": _graph("GET", f"{waba}/subscribed_apps") if waba else None,
        "numeros": _graph("GET", f"{waba}/phone_numbers", fields="id,display_phone_number,status,platform_type") if waba else None,
    }
    return render(request, "conexao.html", contexto)
