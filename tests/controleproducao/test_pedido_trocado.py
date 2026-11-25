"""Processar/Reprocessar refused when the order and its Opportunity name different WBC quotes.

84635 (quote 00126238) was linked to the Opportunity of 00125238; Processar looked the order up by
00125238, wrote the header on 84209 and only stopped at the OPs (25/11/2026). The barrier sits in the
plan (screen and API) and again at run time, before any write; "forçar" does not skip it.
"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from controleproducao.core.recusa import HTTP_DA_RECUSA, Recusa
from controleproducao.modules.pedidos_wbc import acoes, queries, service
from tests.controleproducao.test_api_pedidos_wbc import (  # noqa: F401 - pytest fixtures
    API,
    CABECALHO,
    _conferir,
    _limpa_registros,
    _texto,
    ambiente,
    c,
    lista,
)

# `conftest._sem_conferencia_de_pedido_trocado` swaps both out for the other tests.
_CONFERE_REAL = service.confere_pedido_da_oportunidade
_WBC_DOS_PEDIDOS_REAL = service.wbc_dos_pedidos


def _trocado(pedido):
    return pedido.model_copy(update={"wbc_do_pedido": "00126238"})


class TestPlano:
    @pytest.mark.parametrize("integrados", [False, True])
    def test_recusa_nos_dois_modos(self, lista, integrados) -> None:  # noqa: F811
        p = _trocado(lista[0])
        with pytest.raises(Recusa) as recusa:
            acoes.monta_plano([p, *lista[1:]], [str(p.opp_id)], integrados, force=True)

        assert recusa.value.tipo == "pedido_trocado" and HTTP_DA_RECUSA["pedido_trocado"] == 409
        assert (f"O pedido {p.doc_num} não pode ser processado: ele é do orçamento WBC 00126238, "
                f"mas está ligado à oportunidade do orçamento {p.orc_num_masc}") in recusa.value.mensagem
        assert recusa.value.dados == {"pedido_trocado": {
            str(p.doc_num): {"wbc_do_pedido": "00126238", "wbc_da_oportunidade": p.orc_num_masc}}}

    def test_pedido_certo_segue(self, lista) -> None:  # noqa: F811
        plano = acoes.monta_plano([_trocado(lista[0]), *lista[1:]], [str(lista[1].opp_id)], False)
        assert [i["Pedido"] for i in plano.itens] == [lista[1].doc_num]


def test_api_e_tela_mostram_o_mesmo_texto(c, ambiente) -> None:  # noqa: F811
    ambiente[0] = _trocado(ambiente[0])

    resposta = _conferir(c, [ambiente[0].opp_id])
    tela = _texto(
        c.post("/pedidos-wbc/processar/conferir", data={"opp_ids": [str(ambiente[0].opp_id)]}).text
    )
    lista_api = c.get(f"{API}/pedidos", headers=CABECALHO).json()["pedidos"]
    pagina = _texto(c.get("/pedidos-wbc").text)

    assert resposta.status_code == 409
    assert resposta.json()["tipo"] == "pedido_trocado"
    assert resposta.json()["motivo"] in tela
    assert "Pedido ligado à oportunidade de outro orçamento" in tela
    linha = next(p for p in lista_api if p["pedido"] == ambiente[0].doc_num)
    assert linha["pedido_trocado"] is True and linha["wbc_do_pedido"] == "00126238"
    assert "Oportunidade de outro orçamento" in pagina


class TestNaExecucao:
    def _monta(self, monkeypatch, doc_entry_da_oportunidade: str):
        monkeypatch.setattr(service, "confere_pedido_da_oportunidade", _CONFERE_REAL)
        monkeypatch.setattr(service, "_busca_orcamentos_wbc", AsyncMock(return_value=[]))
        monkeypatch.setattr(
            service, "_get_id_orcamentos_pedido",
            AsyncMock(return_value={"DocEntry": 18852, "CardCode": "C002813", "DocNum": 84209,
                                    "NotaEspelho": "N"}),
        )
        monkeypatch.setattr(service, "_pega_doc_entry_ped",
                            AsyncMock(return_value=doc_entry_da_oportunidade))
        nao_grava = AsyncMock(side_effect=AssertionError("não devia gravar"))
        for nome in ("preenche_tabela", "preenche_log", "atualiza_pedido_tabela"):
            monkeypatch.setattr(service, nome, nao_grava)
        leitor = MagicMock()
        leitor.fetch_all = MagicMock(return_value=[{"DocNum": 84635}])
        return leitor

    @pytest.mark.parametrize("modo", ["processar", "reprocessar"])
    def test_oportunidade_sem_o_numero_recusa_sem_gravar(self, monkeypatch, modo) -> None:
        leitor = self._monta(monkeypatch, "")
        rodar = (service.processar_pedidos_novos(None, None, leitor, ["00125238"], force=True)
                 if modo == "processar"
                 else service.reprocessar_pedidos_integrados(None, None, leitor, ["00125238"]))

        erro = asyncio.run(rodar)["com_erro"][0]

        assert erro["pedido_trocado"] is True
        assert erro["motivo"] == (
            "Orçamento WBC 00125238: o pedido com este número no SAP é o 84209, mas nenhuma "
            "oportunidade tem o Nº WBC 00125238. Nada foi gravado. Corrija no SAP o vínculo do "
            "pedido com a oportunidade (e o Nº WBC da oportunidade) e processe de novo."
        )

    def test_oportunidade_aponta_outro_pedido(self, monkeypatch) -> None:
        leitor = self._monta(monkeypatch, "21301")
        erro = asyncio.run(
            service.processar_pedidos_novos(None, None, leitor, ["00125238"])
        )["com_erro"][0]
        assert "é o 84209, mas pela oportunidade, o pedido 84635." in erro["motivo"]

    def test_mesmo_pedido_passa(self) -> None:
        leitor = MagicMock()
        leitor.fetch_all = MagicMock(return_value=[{"DocEntry": 18852}])
        assert asyncio.run(_CONFERE_REAL(
            leitor, "00125238", {"DocEntry": 18852, "DocNum": 84209})) is None


def test_consulta_do_wbc_dos_pedidos() -> None:
    leitor = MagicMock()
    leitor.fetch_all = MagicMock(return_value=[{"DocNum": 84635, "Orcamento": "00126238"}])
    assert asyncio.run(_WBC_DOS_PEDIDOS_REAL(leitor, [84635, 84635])) == {84635: "00126238"}
    sql, params = leitor.fetch_all.call_args.args
    assert params == (84635,) and '"U_INO_COTWBC"' in queries.WBC_DOS_PEDIDOS
