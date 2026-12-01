"""autorizacao_producao — who released (or denied) an order's production on WhatsApp.

Web plan: PLANO_PEDIDOS_AUTORIZAR_PRODUCAO.

The order's ``ORDR.U_ALTA_Prod_Lib`` (S/N) already comes from the status view as ``autorizacao_producao``.
Who asked, when and why live only on the OrçaView side: each answer is written to SAP by the .90, and that
write leaves a row in the Supabase table ``pedidos_sap_alteracoes`` (``acao='autorizacao-producao'``,
``pessoa`` = who answered, ``momento`` = when, ``detalhe`` = who asked, when and the reason; rows from
before 01/12/2026 have no ``detalhe``). This module reads the newest such row for the
``GET /pedidos/<n>/situacao`` block. Read only: nothing here writes Supabase or SAP.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

__all__ = ["ACAO", "TABELA", "bloco", "ler"]

TABELA = "pedidos_sap_alteracoes"
ACAO = "autorizacao-producao"
COLUNAS = "momento,pessoa,mudancas,detalhe,resultado"
_BR = ZoneInfo("America/Sao_Paulo")
_SUFIXO_WHATSAPP = " (WhatsApp)"


def ler(cliente: Any, doc_num: int) -> list[dict[str, Any]]:
    """The order's newest authorization rows (newest first). Raises on any base failure (the caller → ``null``)."""
    res = (cliente.table(TABELA).select(COLUNAS)
           .eq("fonte", "tela").eq("acao", ACAO).eq("doc_num", int(doc_num))
           .order("momento", desc=True).limit(5).execute())
    return list(res.data or [])


def _valor(linha: dict[str, Any]) -> str:
    """What the row wrote to ``U_ALTA_Prod_Lib`` ("S", "N" or "" for an undo)."""
    for m in linha.get("mudancas") or []:
        if isinstance(m, dict) and m.get("campo") == "autorizacao_producao":
            return str(m.get("depois") or "")
    return ""


def _br(iso: Any) -> str | None:
    try:
        return datetime.fromisoformat(str(iso)).astimezone(_BR).isoformat(timespec="seconds") if iso else None
    except ValueError:
        return None


def bloco(linhas: list[dict[str, Any]] | None, sn: str | None) -> dict[str, Any] | None:
    """What the API publishes for an order whose ``autorizacao_producao`` is ``sn``.

    ``None`` when ``sn`` is not S/N (nothing to explain) or the base could not be read (``linhas`` None).
    With S/N and no matching row (set straight in SAP, or the row was lost), ``registrado`` is false and the
    names/dates are ``null``: the view's S/N is still the truth.
    """
    sn = str(sn or "").strip().upper()
    if sn not in ("S", "N") or linhas is None:
        return None
    situacao = "liberada" if sn == "S" else "negada"
    # The newest row that did not fail: an undo after it ("") means the S/N now in SAP did not come from here.
    linha = next((x for x in linhas if x.get("resultado") != "falhou"), None)
    if linha is None or _valor(linha) != sn:
        return {"situacao": situacao, "registrado": False, "autorizado_por": None, "respondido_em": None,
                "pedido_por": None, "pedido_em": None, "motivo": None, "canal": None}
    d = linha.get("detalhe") if isinstance(linha.get("detalhe"), dict) else {}
    pessoa = str(linha.get("pessoa") or "")
    return {
        "situacao": situacao,
        "registrado": True,
        "autorizado_por": d.get("aprovador") or pessoa.removesuffix(_SUFIXO_WHATSAPP) or None,
        "respondido_em": _br(linha.get("momento")),
        "pedido_por": d.get("pedido_por") or None,
        "pedido_em": _br(d.get("pedido_em")),
        "motivo": d.get("motivo") or None,
        "canal": d.get("canal") or ("WhatsApp da Mira" if pessoa.endswith(_SUFIXO_WHATSAPP) else None),
    }
