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


_TELA = {"momento": "2026-12-11T16:11:55+00:00", "pessoa": "marcelo.miranda@altamira.com.br",
         "acao": "gravar-cabecalho", "resultado": "ok",
         "mudancas": [{"campo": "entrega_pedido", "depois": "Bloqueada"},
                      {"campo": "autorizacao_producao", "depois": "S"}],
         "detalhe": {"liberacao": True, "por_nome": "Marcelo Miranda",
                     "texto": "Produção liberada sem sinal, Entrega bloqueada"}}


def test_liberada_na_tela_do_pedidos_e_registrada():
    """84656 (11/12/2026): released on the Pedidos header by a release editor -- registered, by name."""
    b = ap.bloco([_TELA, _LINHA], "S")
    assert b == {"situacao": "liberada", "registrado": True, "autorizado_por": "Marcelo Miranda",
                 "respondido_em": "2026-12-11T13:11:55-03:00", "pedido_por": None, "pedido_em": None,
                 "motivo": None, "canal": "Tela do Pedidos"}
    # Taken back on the header (Produção Não clears it): the S now in SAP is not explained by an older row.
    tirada = {**_TELA, "momento": "2026-12-11T17:00:00+00:00",
              "mudancas": [{"campo": "entrega_pedido", "depois": "BloqProd"},
                           {"campo": "autorizacao_producao", "depois": ""}]}
    assert ap.bloco([tirada, _TELA], "S")["registrado"] is False


class _Consulta:
    """The chain ``table().select().eq().in_().eq().order().limit().execute()`` over fixed rows."""

    def __init__(self, linhas):
        self.linhas, self.filtros = linhas, []

    def __getattr__(self, nome):
        def passo(*args, **_kw):
            self.filtros.append((nome, args))
            return self
        return passo

    def execute(self):
        return type("R", (), {"data": self.linhas})()


def test_ler_pega_whatsapp_e_tela_so_quando_mexe_na_autorizacao():
    so_texto = {**_TELA, "mudancas": [{"campo": "observacoes", "depois": "x"}]}
    consulta = _Consulta([so_texto, _TELA, {**_LINHA, "acao": "autorizacao-producao"}])
    cliente = type("C", (), {"table": lambda self, _t: consulta})()
    linhas = ap.ler(cliente, 84656)
    assert [x["momento"] for x in linhas] == [_TELA["momento"], _LINHA["momento"]]
    assert ("in_", ("acao", ["autorizacao-producao", "gravar-cabecalho"])) in consulta.filtros
