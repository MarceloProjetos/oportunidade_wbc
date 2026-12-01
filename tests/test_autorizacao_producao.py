"""autorizacao_producao: the block of who released (or denied) an order's production on WhatsApp."""
from __future__ import annotations

import autorizacao_producao as ap

_LINHA = {"momento": "2026-12-01T14:34:29+00:00", "pessoa": "Paulo Victor (WhatsApp)", "resultado": "ok",
          "mudancas": [{"campo": "autorizacao_producao", "depois": "S"}],
          "detalhe": {"autorizacao": "liberada", "aprovador": "Paulo Victor", "pedido_por": "Marcelo Miranda",
                      "pedido_em": "2026-12-01T11:33:00-03:00", "motivo": "teste", "canal": "WhatsApp da Mira"}}


def test_liberada_com_detalhe():
    b = ap.bloco([_LINHA], "S")
    assert b == {"situacao": "liberada", "registrado": True, "autorizado_por": "Paulo Victor",
                 "respondido_em": "2026-12-01T11:34:29-03:00", "pedido_por": "Marcelo Miranda",
                 "pedido_em": "2026-12-01T11:33:00-03:00", "motivo": "teste", "canal": "WhatsApp da Mira"}


def test_linha_antiga_sem_detalhe_usa_pessoa_e_momento():
    b = ap.bloco([{**_LINHA, "detalhe": None}], "S")
    assert b["autorizado_por"] == "Paulo Victor" and b["canal"] == "WhatsApp da Mira"
    assert b["respondido_em"] == "2026-12-01T11:34:29-03:00"
    assert b["pedido_por"] is None and b["motivo"] is None


def test_sem_sn_ou_base_fora_e_null():
    assert ap.bloco([_LINHA], "") is None
    assert ap.bloco(None, "S") is None


def test_desfeita_depois_nao_explica_o_sn_de_agora():
    desfeita = {**_LINHA, "momento": "2026-12-01T15:00:00+00:00", "detalhe": {"autorizacao": "desfeita"},
                "mudancas": [{"campo": "autorizacao_producao", "depois": ""}]}
    b = ap.bloco([desfeita, _LINHA], "S")
    assert b["registrado"] is False and b["autorizado_por"] is None and b["situacao"] == "liberada"


def test_linha_que_falhou_e_pulada():
    falhou = {**_LINHA, "resultado": "falhou", "mudancas": [{"campo": "autorizacao_producao", "depois": "N"}]}
    assert ap.bloco([falhou, _LINHA], "S")["registrado"] is True
