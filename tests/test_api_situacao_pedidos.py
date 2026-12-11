"""Testes das 2 rotas de Situacao dos Pedidos (F3) -- sem HANA.

O que se testa aqui e' a **borda HTTP**: codigo de status, corpo e a traducao de erro de
dominio. A logica de recorte ja tem dono (``test_situacao_pedidos``), e a leitura tambem
(``test_situacao_pedidos_hana``) -- repeti-la aqui so faria a suite doer duas vezes pelo
mesmo bug.

A dublagem e' no ``fetch_status_pedidos``: dali para dentro roda o codigo de verdade
(normalizar, filtrar, resumir), entao um erro no encadeamento das rotas aparece.

Plano: ``PLANO_SITUACAO_PEDIDOS_MCP.md (removido em 2026-09-29)``.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest

pytest.importorskip('flask')

import api as apimod  # noqa: E402
import sap_montagem_labels  # noqa: E402
import situacao_pedidos as sit_ped  # noqa: E402
import situacao_pedidos_hana as hana  # noqa: E402
from config import reset_settings  # noqa: E402

#: Os 3 campos de entrega que a B4 acrescentou ao perfil `resumo` (D4): a API resolve
#: o endereco e entrega pronto, entao quem esta no default NAO recebe o ShipTo e nao
#: tem como escolher errado. Nao entram em `CAMPOS_RESUMO` porque aquilo e' do nucleo
#: portado; sao acrescentados em `api._resumir`.
CAMPOS_ENTREGA_RESUMO = {"entrega_linha", "entrega_cidade_uf", "entrega_difere",
                         # PLANO_ENTREGA_FUTURA: why a pedido closed in SAP reads "Aberto"
                         "faturamento", "remessa", "faturado_em",
                         # Every order on the list carries its status (2026-11-04)
                         "status_pedido"}


def _row(**over: Any) -> dict[str, Any]:
    """Linha crua da view, como o ``fetch_status_pedidos`` a devolve."""
    base: dict[str, Any] = {
        "DocEntry": 15118, "DocNum": 83554, "Data_Pedido": "2026-01-21",
        "CardCode": "C005324", "CardName": "JKV MADEIRAS E FERRAGENS COMERCIAL LTDA",
        "GroupNum": 967, "PymntGroup": "100% ENTREGA", "Integrar": "S",
        "Financeiro": "Liberado", "Sinal": "N", "Producao": "Liberada",
        "Entrega": "Liberada", "Data_Entrega": "2026-02-25",
        "Prazo_Entrega": "23/02 A 27/02", "Atrasado": "N", "DDO": "N", "Peso": 100.0,
        "StatusPedido": "Aberto", "Data_Lib_Fin": "2026-01-22",
        "Data_Lib_Prod": "2026-01-23", "Data_Pagto": None,
        "Total_OS": 5, "Total_OS_Fechadas": 3,
        "CotacaoWbc": "00125238", "VersaoWbc": "A", "MontagemCod": "3",
        "MontagemTexto": ".", "MontagemValor": 9700.0,
        "MontadorCnpj": "67.133.900/0001-88",
        "MontadorNome": "MONTARIM MONTAGENS INDUSTRIAIS LTDA",
        "DocTotal": 41250.0, "DocCur": "R$", "SlpCode": 12, "Vendedor": "MARCOS",
        # Endereco (RDR12). O default e' o caso de 86% dos pedidos: so o Ponto de
        # Entrega (ShipTo) preenchido, sem Local de Entrega.
        "StreetS": "AV NOSSA SENHORA DO CARMO", "StreetNoS": "279",
        "BuildingS": None, "BlockS": "CARMO", "CityS": "BELO HORIZONTE",
        "StateS": "MG", "ZipCodeS": "30330000", "CountyS": "1410",
        "CountryS": "BR", "_MunicipioPonto": "Belo Horizonte",
    }
    base.update(over)
    return base


def _ha(dias: int) -> str:
    """Data ISO de N dias atras.

    RELATIVA a hoje, e nao fixa: a rota nao aceita ``hoje=`` (o cliente HTTP nao tem como
    passar), entao a regra dos 10 dias e' medida contra o relogio de verdade. Com data
    fixa no fixture, o teste passaria hoje e mentiria daqui a um mes.
    """
    return (date.today() - timedelta(days=dias)).isoformat()


#: O lote das asserções: 1 limpo, 1 travado nas 3 etapas ha 48 dias, 1 travado so no
#: financeiro e ha 5 dias (abaixo do limite), 1 fechado com a producao travada.
LOTE = [
    _row(Data_Pedido=_ha(3)),
    _row(DocEntry=2, DocNum=84260, CardName="FLOW X INTERNATIONAL BRASIL LTDA",
         Data_Pedido=_ha(48), Financeiro="Bloqueado", Producao="Bloqueada",
         Entrega="Bloqueada", Sinal="S",
         PymntGroup="30% SINAL / 20% ENTREGA / 30% 45DDL / 10% 65DDL / 10% 85DDL"),
    _row(DocEntry=3, DocNum=84293, CardName="COMPANHIA DE CIMENTO CAMPEAO",
         Data_Pedido=_ha(5), Financeiro="Bloqueado",
         MontadorCnpj="", MontadorNome=""),
    _row(DocEntry=4, DocNum=83100, Data_Pedido=_ha(200), StatusPedido="Fechado",
         Producao="Bloqueada"),
]


def _ordr(**over: Any) -> dict[str, Any]:
    """Resposta do ``consultar_status_pedido`` (ORDR), como a rota a recebe."""
    base: dict[str, Any] = {
        'pedido_existe': True, 'pedido_cancelado': False, 'pedido_status': 'Aberto',
        'card_code': 'C011388', 'card_name': 'DIVENA AUTOMOVEIS LTDA',
        'data_pedido': '2026-08-18', 'valor_total': 12345.67, 'moeda': 'R$',
    }
    base.update(over)
    return base


@pytest.fixture
def client(monkeypatch):
    """API aberta (sem OS_API_KEY) + HANA dublado no ``fetch_status_pedidos``."""
    monkeypatch.delenv('OS_API_KEY', raising=False)
    reset_settings()
    sap_montagem_labels.registrar_fonte(None)   # rótulo pelo fallback, sem rede
    hana.limpar_cache()

    # The single-order route reads the assembly control from Supabase: "base down" by default
    # (block = null); the controle-de-montagem tests swap in a fake base.
    def _sem_base():
        raise RuntimeError("base dublada fora")
    monkeypatch.setattr(apimod, '_supabase', _sem_base)

    idas: list[bool] = []

    def _fake(*, recarregar: bool = False):
        idas.append(recarregar)
        return [dict(r) for r in LOTE]

    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos', _fake)
    monkeypatch.setattr(apimod.sit_ped_hana, 'idade_do_cache_s', lambda: 12.3)
    # ORDR dublada em TODOS os testes: o fallback do 404 le o SAP de verdade, e uma
    # suite que abre conexao HANA passa a depender do ambiente, nao do codigo.
    # O default e' o caso comum -- pedido antigo, existe e nao esta cancelado.
    monkeypatch.setattr(apimod, 'consultar_status_pedido', lambda n: _ordr())
    # Endereco idem: o caminho do pedido cancelado o busca no HANA (a trava do conftest
    # da raiz pegou os 2 testes que abriam a conexao real, 24/09/2026).
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_endereco_do_pedido', lambda n: {})
    apimod.app.config.update(TESTING=True)
    c = apimod.app.test_client()
    c._idas = idas
    return c


def _quebra(monkeypatch, exc: Exception) -> None:
    def _cai(**_k):
        raise exc
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos', _cai)


# --- GET /pedidos/situacao ---------------------------------------------------

def test_lista_sem_filtro_devolve_o_recorte_inteiro(client):
    r = client.get('/pedidos/situacao')
    assert r.status_code == 200
    b = r.get_json()
    assert b['ok'] is True
    assert b['total_no_recorte'] == 4
    assert b['total_filtrado'] == 4
    assert b['kpis'] == {'total': 4, 'atrasados': 0, 'financeiro_bloqueado': 2,
                         'producao_bloqueada': 2, 'entrega_bloqueada': 2}
    assert b['cache_idade_s'] == 12.3
    assert b['gerado_em']


def test_lista_traz_os_montadores_do_recorte(client):
    """A consulta 3 do plano é "todos os dados **incluindo montadores**" — 1 chamada só."""
    m = client.get('/pedidos/situacao').get_json()['montadores']
    assert len(m) == 1
    assert m[0]['nome'] == "MONTARIM MONTAGENS INDUSTRIAIS LTDA"
    assert m[0]['qtd'] == 3          # os 4 menos o que veio sem CNPJ


def test_lista_usa_resumo_por_padrao(client):
    """D4: 236 pedidos com ~40 campos não cabem no contexto de um cliente MCP.

    Desde a B4 (10/09) o resumo leva também os 3 campos de entrega — resolvidos, e
    sem o ShipTo junto: quem está no default não tem como despachar pelo endereço
    errado.
    """
    p = client.get('/pedidos/situacao').get_json()['pedidos'][0]
    assert set(p) == set(sit_ped.CAMPOS_RESUMO) | CAMPOS_ENTREGA_RESUMO
    assert 'valor_total' not in p
    assert 'entrega_endereco' not in p, 'o objeto inteiro é do perfil completo'
    assert 'ponto_entrega' not in str(p), 'o ShipTo não pode chegar ao resumo'


def test_lista_com_campos_completo(client):
    p = client.get('/pedidos/situacao?campos=completo').get_json()['pedidos'][0]
    assert p['valor_total'] == 41250.0
    assert p['vendedor'] == 'MARCOS'
    assert p['montagem']['tipo'] == 'MONTAGEM POR CONTA DE TERCEIROS'


def test_bloqueio_qualquer_pega_as_tres_etapas(client):
    """A consulta 2 do plano."""
    b = client.get('/pedidos/situacao?bloqueio=qualquer').get_json()
    assert {p['doc_num'] for p in b['pedidos']} == {84260, 84293, 83100}
    assert b['total_filtrado'] == 3


def test_bloqueio_por_etapa(client):
    for etapa, esperado in (('financeiro', 2), ('producao', 2), ('entrega', 2)):
        b = client.get(f'/pedidos/situacao?bloqueio={etapa}').get_json()
        assert b['total_filtrado'] == esperado, etapa


def test_kpis_e_montadores_nao_encolhem_com_o_filtro(client):
    """O card diz quantos EXISTEM; o filtro diz quais APARECEM. Igual à tela."""
    b = client.get('/pedidos/situacao?bloqueio=financeiro').get_json()
    assert b['total_filtrado'] == 2
    assert b['total_no_recorte'] == 4
    assert b['kpis']['total'] == 4
    assert len(b['montadores']) == 1


def test_filtro_que_nao_casa_com_nada_e_200_e_nao_404(client):
    """"Não há nada bloqueado" é resposta legítima, não pedido inexistente."""
    b = client.get('/pedidos/situacao?busca=CLIENTE-QUE-NAO-EXISTE').get_json()
    assert b['ok'] is True
    assert b['pedidos'] == []
    assert b['total_filtrado'] == 0


def test_so_atrasados_fin_corta_pelos_10_dias(client):
    b = client.get('/pedidos/situacao?so_atrasados_fin=1&campos=completo').get_json()
    assert {p['doc_num'] for p in b['pedidos']} == {84260}
    assert b['pedidos'][0]['alerta_liberacao'].startswith(
        'Mais de 10 dias preso no financeiro')


def test_o_alerta_vem_junto_no_resumo(client):
    p = {x['doc_num']: x for x in client.get('/pedidos/situacao').get_json()['pedidos']}
    assert p[84260]['alerta_liberacao'].startswith('Mais de 10 dias')
    assert p[84293]['alerta_liberacao'] is None   # bloqueado, mas recente
    assert p[83554]['alerta_liberacao'] is None   # liberado


def test_status_e_montador_e_busca(client):
    assert client.get(
        '/pedidos/situacao?status=fechado').get_json()['total_filtrado'] == 1
    assert client.get(
        '/pedidos/situacao?montador=__sem__').get_json()['total_filtrado'] == 1
    assert client.get(
        '/pedidos/situacao?busca=FLOW X').get_json()['total_filtrado'] == 1


def test_parametro_fora_do_dominio_e_422(client):
    for qs in ('bloqueio=comercial', 'status=inventado'):
        r = client.get(f'/pedidos/situacao?{qs}')
        assert r.status_code == 422, qs
        assert r.get_json()['ok'] is False
        assert r.get_json()['error']                 # a mensagem vai inteira no corpo


def test_recarregar_chega_ate_a_camada_hana(client):
    client.get('/pedidos/situacao')
    client.get('/pedidos/situacao?recarregar=1')
    assert client._idas == [False, True]


def test_uma_request_faz_uma_unica_leitura(client):
    """KPIs, lista e montadores saem do MESMO retrato — nunca duas idas ao HANA."""
    client.get('/pedidos/situacao')
    assert len(client._idas) == 1


# --- GET /pedidos/<numero>/situacao ------------------------------------------

def test_pedido_por_docnum(client):
    r = client.get('/pedidos/84260/situacao')
    assert r.status_code == 200
    b = r.get_json()
    assert b['ok'] is True
    assert b['pedido']['doc_num'] == 84260
    assert b['pedido']['financeiro'] == 'Bloqueado'
    assert b['pedido']['producao'] == 'Bloqueado'      # "Bloqueada" canonizado
    assert b['pedido']['valor_total'] == 41250.0       # default aqui é completo
    assert b['cache_idade_s'] == 12.3
    # o mesmo par de GET /ordens-servico/<nped>, em TODA resposta desta rota
    assert b['fonte'] == 'view'
    assert b['status_pedido'] == 'Aberto' and b['pedido_cancelado'] is False


def test_pedido_por_docentry(client):
    """DocEntry ≠ DocNum — confundir os dois devolveria outro pedido, calado."""
    b = client.get('/pedidos/2/situacao?chave=docentry').get_json()
    assert b['pedido']['doc_num'] == 84260
    assert b['pedido']['doc_entry'] == 2
    # o mesmo número como DocNum não existe no recorte
    assert client.get('/pedidos/2/situacao').status_code == 404


def test_pedido_com_campos_resumo(client):
    p = client.get('/pedidos/84260/situacao?campos=resumo').get_json()['pedido']
    assert set(p) == set(sit_ped.CAMPOS_RESUMO) | CAMPOS_ENTREGA_RESUMO


def test_pedido_fora_do_recorte_e_404_que_nao_mente(client):
    """404 = "não está na view", NUNCA "sem bloqueio"."""
    r = client.get('/pedidos/70000/situacao')
    assert r.status_code == 404
    b = r.get_json()
    assert b['ok'] is False
    assert b['pedido'] == 70000
    assert 'fora do recorte' in b['error']
    assert 'NAO quer dizer que ele esteja sem bloqueio' in b['error']
    # e nunca mudo: quem consome decide pelo `motivo`, não pelo texto
    assert b['motivo'] == 'fora_do_recorte'
    assert b['status_pedido'] == 'Aberto' and b['pedido_cancelado'] is False


# --- pedido fechado no SAP (83411, 2026-10-14) ---------------------------------
# Fora da view e fechado (entregue/faturado): o chip de quem consome escrevia
# "sem situação". Fechado É uma situação — mesmo caminho e formato do cancelado.

def test_pedido_fechado_responde_200_dizendo_fechado(client, monkeypatch):
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_status='Fechado'))
    r = client.get('/pedidos/83411/situacao')
    assert r.status_code == 200
    b = r.get_json()
    assert b['ok'] is True and b['fonte'] == 'ordr'
    assert b['status_pedido'] == 'Fechado' and b['pedido_cancelado'] is False
    assert b['aviso']['tipo'] == 'pedido_fechado'
    p = b['pedido']
    assert p['doc_num'] == 83411 and p['status_pedido'] == 'Fechado'
    assert (p['financeiro'], p['producao'], p['entrega']) == ('Fechado',) * 3
    assert p['alerta_liberacao'] is None and p['fin_liberacao_atrasada'] is False
    # NF não foi consultada: null ("não se sabe"), nunca um false que diga "sem NF"
    assert p['primeira_nf_emitida'] is None


def test_pedido_fechado_tem_o_mesmo_formato_do_caminho_da_view(client, monkeypatch):
    da_view = client.get('/pedidos/84260/situacao').get_json()['pedido']
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_status='Fechado'))
    assert set(client.get('/pedidos/83411/situacao').get_json()['pedido']) == set(da_view)
    resumo = client.get('/pedidos/83411/situacao?campos=resumo').get_json()['pedido']
    assert set(resumo) == set(sit_ped.CAMPOS_RESUMO) | CAMPOS_ENTREGA_RESUMO
    assert resumo['financeiro'] == 'Fechado'


# --- pedido cancelado no SAP (incidente 84282/84305/84314, 2026-09-03) -------
# A view exclui cancelado; até 03/09 a rota devolvia 404 mudo e a tela de quem consome
# escrevia "sem situação" para pedido que o usuário tinha cancelado. Cancelado É uma
# situação — e o formato tem de ser o MESMO, senão o consumidor precisa de outro `if`.

def test_pedido_cancelado_responde_200_dizendo_cancelado(client, monkeypatch):
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_cancelado=True, pedido_status='Cancelado'))
    r = client.get('/pedidos/84282/situacao')
    assert r.status_code == 200
    b = r.get_json()
    assert b['ok'] is True
    assert b['fonte'] == 'ordr'
    assert b['status_pedido'] == 'Cancelado' and b['pedido_cancelado'] is True
    assert b['aviso']['tipo'] == 'pedido_cancelado'
    p = b['pedido']
    assert p['doc_num'] == 84282
    assert p['status_pedido'] == 'Cancelado'
    # as 3 etapas dizem Cancelado: o chip da tela passa a escrever isso sem mudar nada
    assert (p['financeiro'], p['producao'], p['entrega']) == ('Cancelado',) * 3
    # identidade vem da ORDR — a linha não fica anônima
    assert p['card_name'] == 'DIVENA AUTOMOVEIS LTDA'
    assert p['data_pedido'] == '2026-08-18' and p['valor_total'] == 12345.67
    # cancelado NUNCA alarma os 10 dias do financeiro
    assert p['alerta_liberacao'] is None and p['fin_liberacao_atrasada'] is False


def test_pedido_cancelado_tem_o_mesmo_formato_do_caminho_da_view(client, monkeypatch):
    """Formato idêntico ao da view — quem acrescentar campo lá não pode esquecer aqui."""
    da_view = client.get('/pedidos/84260/situacao').get_json()['pedido']
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_cancelado=True, pedido_status='Cancelado'))
    cancelado = client.get('/pedidos/84282/situacao').get_json()['pedido']
    assert set(cancelado) == set(da_view)
    assert set(client.get('/pedidos/84282/situacao?campos=resumo')
               .get_json()['pedido']) == set(sit_ped.CAMPOS_RESUMO) | CAMPOS_ENTREGA_RESUMO


def test_pedido_nao_encontrado_na_ordr_e_404_com_motivo(client, monkeypatch):
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_existe=False, pedido_status=None))
    b = client.get('/pedidos/99999/situacao').get_json()
    assert b['motivo'] == 'pedido_nao_encontrado'
    assert b['status_pedido'] is None and b['pedido_cancelado'] is False


def test_sap_fora_e_indeterminado_e_nunca_vira_sem_bloqueio(client, monkeypatch):
    """SAP mudo → ``indeterminado``. Nem 200, nem "não está cancelado"."""
    for falha in (lambda n: None, _boom):
        monkeypatch.setattr(apimod, 'consultar_status_pedido', falha)
        r = client.get('/pedidos/70000/situacao')
        assert r.status_code == 404
        b = r.get_json()
        assert b['motivo'] == 'indeterminado'
        assert b['pedido_cancelado'] is None    # null = não se sabe, não "não"
        assert 'INDETERMINADA' in b['error']


def test_por_docentry_nao_pergunta_a_ordr(client, monkeypatch):
    """A ORDR só procura por DocNum: traduzir na marra devolveria OUTRO pedido."""
    monkeypatch.setattr(apimod, 'consultar_status_pedido', _boom)
    b = client.get('/pedidos/70000/situacao?chave=docentry').get_json()
    assert b['motivo'] == 'fora_do_recorte' and b['chave'] == 'doc_entry'


def _boom(_n):
    raise RuntimeError('hana caiu')


def test_numero_invalido_e_400(client):
    for numero in ('abc', '0', '-5'):
        r = client.get(f'/pedidos/{numero}/situacao')
        assert r.status_code == 400, numero


def test_numero_ambiguo_e_409_e_nunca_o_primeiro(client, monkeypatch):
    """DocNum repetido é recusado, nunca resolvido por ``[0]``."""
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos',
                        lambda **_k: [_row(DocNum=84260, DocEntry=1),
                                      _row(DocNum=84260, DocEntry=2)])
    r = client.get('/pedidos/84260/situacao')
    assert r.status_code == 409
    assert r.get_json()['total'] == 2


# --- falhas do SAP -----------------------------------------------------------

def test_hana_fora_do_ar_e_503_com_a_mensagem(client, monkeypatch):
    _quebra(monkeypatch, hana.SAPIndisponivel('SAP HANA fora do ar.'))
    for url in ('/pedidos/situacao', '/pedidos/84260/situacao'):
        r = client.get(url)
        assert r.status_code == 503, url
        assert r.get_json()['error'] == 'SAP HANA fora do ar.'


def test_guarda_de_volume_e_422(client, monkeypatch):
    """View que mudou de natureza é erro de domínio, não indisponibilidade."""
    _quebra(monkeypatch, sit_ped.ValidationError('a view mudou de natureza'))
    r = client.get('/pedidos/situacao')
    assert r.status_code == 422
    assert 'mudou de natureza' in r.get_json()['error']


def test_erro_inesperado_vira_502_e_nao_500_mudo(client, monkeypatch):
    _quebra(monkeypatch, RuntimeError('boom'))
    for url in ('/pedidos/situacao', '/pedidos/84260/situacao'):
        r = client.get(url)
        assert r.status_code == 502, url
        assert r.get_json()['ok'] is False
        assert 'boom' not in r.get_json()['error']   # detalhe interno fica no log


# --- autenticação ------------------------------------------------------------

def test_as_duas_rotas_exigem_a_chave(client, monkeypatch):
    """Rota nova sem guarda é a classe de bug que o ``requer_chave`` existe para matar."""
    monkeypatch.setenv('OS_API_KEY', 'segredo')
    reset_settings()
    try:
        for url in ('/pedidos/situacao', '/pedidos/84260/situacao'):
            assert client.get(url).status_code == 401, url
            assert client.get(url, headers={'X-API-Key': 'segredo'}).status_code == 200
    finally:
        reset_settings()


# --- endereco de entrega nas 2 rotas (B4) -----------------------------------
# A API RESOLVE, quem consome nao escolhe. O objeto inteiro so no `completo`; o
# `resumo` leva os 3 campos ja resolvidos, sem o ShipTo junto.

#: O pedido 84348 real: entrega em Juiz de Fora, Ponto de Entrega em Belo Horizonte.
_LOCAL_DIFERENTE = {
    "StrtDlvryP": "AVENIDA DEUSDEDITH SALGADO", "StrNoDlvrP": "4010",
    "BlckDlvryP": "SALVATERRA", "CityDlvryP": "JUIZ DE FORA", "StatDlvryP": "MG",
    "ZipDlvryP": "36033000", "CntyDlvryP": "1763", "CtryDlvryP": "BR",
    "_MunicipioLocal": "Juiz de Fora",
}


def test_completo_traz_o_endereco_de_despacho_ja_resolvido(client, monkeypatch):
    """O caso que motivou a frente B: despachar pelo ShipTo erraria a cidade."""
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos',
                        lambda **_k: [_row(DocNum=84348, **_LOCAL_DIFERENTE)])
    e = client.get('/pedidos/84348/situacao').get_json()['pedido']['entrega_endereco']

    assert e['fonte'] == 'local_entrega' and e['difere_do_ponto_de_entrega'] is True
    assert e['cidade'] == 'JUIZ DE FORA' and e['cep'] == '36033-000'
    assert e['linha'].endswith('36033-000 JUIZ DE FORA-MG')
    # o ShipTo continua na resposta, mas aninhado — referência, não destino
    assert e['ponto_entrega']['cidade'] == 'BELO HORIZONTE'


def test_sem_local_de_entrega_o_endereco_e_o_ponto(client):
    """86% dos pedidos. O `_row` padrão não tem Local de Entrega."""
    e = client.get('/pedidos/83554/situacao').get_json()['pedido']['entrega_endereco']
    assert e['fonte'] == 'ponto_entrega' and e['difere_do_ponto_de_entrega'] is False
    assert e['cidade'] == 'BELO HORIZONTE' and e['cep'] == '30330-000'


def test_o_resumo_leva_o_endereco_resolvido_e_nao_o_shipto(client, monkeypatch):
    """D4: no default, quem consome não recebe as duas opções — recebe a certa."""
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos',
                        lambda **_k: [_row(DocNum=84348, **_LOCAL_DIFERENTE)])
    p = client.get('/pedidos/situacao').get_json()['pedidos'][0]

    assert p['entrega_cidade_uf'] == 'JUIZ DE FORA-MG'
    assert p['entrega_difere'] is True
    assert p['entrega_linha'].startswith('AVENIDA DEUSDEDITH SALGADO, 4010')
    assert 'BELO HORIZONTE' not in str(p), 'o ShipTo não pode vazar para o resumo'


def test_pedido_cancelado_le_a_rdr12_em_vez_de_devolver_nulos(client, monkeypatch):
    """D5. A chave não pode faltar só no caminho do cancelado."""
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_cancelado=True, pedido_status='Cancelado'))
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_endereco_do_pedido',
                        lambda n: dict(_LOCAL_DIFERENTE))
    e = client.get('/pedidos/84282/situacao').get_json()['pedido']['entrega_endereco']

    assert e['fonte'] == 'local_entrega' and e['cidade'] == 'JUIZ DE FORA'


def test_endereco_do_cancelado_indisponivel_nao_derruba_a_resposta(client, monkeypatch):
    """O endereço não vale mais que a informação de que o pedido está cancelado."""
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_cancelado=True, pedido_status='Cancelado'))
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_endereco_do_pedido', _boom)
    b = client.get('/pedidos/84282/situacao')

    assert b.status_code == 200
    p = b.get_json()['pedido']
    assert p['financeiro'] == 'Cancelado'
    assert p['entrega_endereco']['linha'] is None          # a chave existe, vazia
    assert p['entrega_endereco']['fonte'] == 'ponto_entrega'


def test_pedido_sem_linha_crua_recebe_o_endereco_vazio_com_as_mesmas_chaves(client, monkeypatch):
    """Defensivo: o casamento é por DocEntry; sem par, nada de `None` solto."""
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_cancelado=True, pedido_status='Cancelado'))
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_endereco_do_pedido', lambda n: {})
    cancelado = client.get('/pedidos/84282/situacao').get_json()['pedido']
    da_view = client.get('/pedidos/83554/situacao').get_json()['pedido']

    assert set(cancelado['entrega_endereco']) == set(da_view['entrega_endereco'])


# --- liberacao real + primeira NF (PLANO_DATAS_LIBERACAO_NF) ----------------

CAMPOS_LIBERACAO_NF = {"lib_fin_em", "sinal_pago_em", "lib_producao_em", "lib_entrega_em",
                       "data_criacao_pn", "representante", "nf_doc_num",
                       "nf_numero_fiscal", "nf_data", "primeira_nf_emitida", "incoterms",
                       "obs_montagem"}

_LIBERACAO = {"Sinal": "S", "_LibFinEm": "2026-09-23T16:51:16-03:00",
              "_SinalPagoEm": "2026-09-24T10:15:00-03:00", "_DataCriacaoPN": "2025-03-10",
              "_Representante": "Neto", "_NfDocNum": 5729, "_NfNumeroFiscal": 32228,
              "_NfData": "2026-09-17", "_Incoterms": "CIF - Remetente",
              "_ObsMontagem": "Entregar desmontado.\nContato: 11 2295-5614"}


def test_o_completo_traz_a_liberacao_real_e_a_primeira_nf(client, monkeypatch):
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos',
                        lambda **_k: [_row(**_LIBERACAO)])
    p = client.get('/pedidos/83554/situacao').get_json()['pedido']
    assert CAMPOS_LIBERACAO_NF <= set(p)
    assert p['lib_producao_em'] == p['lib_entrega_em'] == '2026-09-24T10:15:00-03:00'
    assert (p['nf_doc_num'], p['nf_numero_fiscal'], p['primeira_nf_emitida']) == (5729, 32228, True)
    assert p['representante'] == 'Neto' and p['vendedor'] == 'MARCOS'
    assert p['incoterms'] == 'CIF - Remetente'
    assert p['obs_montagem'] == 'Entregar desmontado.\nContato: 11 2295-5614'
    # Os campos antigos ficam como estavam: nada muda de nome nem de valor.
    assert p['data_lib_prod'] == '2026-01-23'
    lista = client.get('/pedidos/situacao?campos=completo').get_json()['pedidos'][0]
    assert lista['lib_producao_em'] == p['lib_producao_em']


def test_o_resumo_nao_ganha_os_campos_novos(client, monkeypatch):
    """D6: o resumo espelha as colunas da tela."""
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos',
                        lambda **_k: [_row(**_LIBERACAO)])
    p = client.get('/pedidos/situacao').get_json()['pedidos'][0]
    assert not (CAMPOS_LIBERACAO_NF & set(p))


def test_linha_sem_as_chaves_injetadas_responde_nulo_e_nao_quebra(client):
    """Consulta de liberacao que falhou deixa as chaves de fora: a rota segue de pe."""
    p = client.get('/pedidos/83554/situacao').get_json()['pedido']
    assert CAMPOS_LIBERACAO_NF <= set(p)
    assert p['lib_producao_em'] is None and p['primeira_nf_emitida'] is False


# --- entrega futura (PLANO_ENTREGA_FUTURA, 2026-10-16) ------------------------------
# SAP closes the pedido on the 5922/6922 NF before the goods leave: it leaves the view, but
# for the factory it is open. 200 by the ORDR path, never "Fechado", never a 404.

def _entrega_futura(**over):
    campos = {'pedido_status': 'Aberto', 'data_entrega': '2026-11-17', 'faturamento': 'entrega_futura',
              'remessa': 'nenhuma', 'faturado_em': '2026-10-07'}
    return _ordr(**{**campos, **over})


def test_entrega_futura_responde_200_aberto_com_aviso(client, monkeypatch):
    monkeypatch.setattr(apimod, 'consultar_status_pedido', lambda n: _entrega_futura())
    r = client.get('/pedidos/84464/situacao')
    assert r.status_code == 200
    b = r.get_json()
    assert b['fonte'] == 'ordr' and b['status_pedido'] == 'Aberto' and b['pedido_cancelado'] is False
    assert b['aviso']['tipo'] == 'entrega_futura'
    assert (b['faturamento'], b['remessa'], b['faturado_em']) == ('entrega_futura', 'nenhuma', '2026-10-07')
    p = b['pedido']
    assert p['status_pedido'] == 'Aberto'
    assert (p['financeiro'], p['producao'], p['entrega']) == ('Entrega futura',) * 3
    assert p['atrasado'] is None and p['primeira_nf_emitida'] is True
    assert p['data_entrega'] == '2026-11-17'


def test_entrega_futura_tem_o_mesmo_formato_do_caminho_da_view(client, monkeypatch):
    da_view = client.get('/pedidos/84260/situacao').get_json()['pedido']
    monkeypatch.setattr(apimod, 'consultar_status_pedido', lambda n: _entrega_futura(remessa='parcial'))
    assert set(client.get('/pedidos/84407/situacao').get_json()['pedido']) == set(da_view)


def test_remessa_completa_responde_fechado_como_antes(client, monkeypatch):
    monkeypatch.setattr(apimod, 'consultar_status_pedido', lambda n: _ordr(
        pedido_status='Fechado', faturamento='entrega_futura', remessa='completa',
        faturado_em='2026-06-08'))
    b = client.get('/pedidos/83919/situacao').get_json()
    assert b['status_pedido'] == 'Fechado' and b['aviso']['tipo'] == 'pedido_fechado'
    assert b['remessa'] == 'completa'


def test_campos_de_faturamento_em_toda_resposta(client, monkeypatch):
    """View path: null (open pedido, invoices not read). 404 path: what the ORDR said."""
    b = client.get('/pedidos/84260/situacao').get_json()
    assert (b['faturamento'], b['remessa'], b['faturado_em']) == (None, None, None)
    b = client.get('/pedidos/70000/situacao').get_json()
    assert b['motivo'] == 'fora_do_recorte' and 'faturamento' in b and b['faturamento'] is None


def test_entrega_futura_na_view_responde_aberto_com_aviso(client, monkeypatch):
    """84464 is IN the view with StatusPedido 'Fechado'; the injection reopened the raw row."""
    linha = _row(DocEntry=20055, DocNum=84464, StatusPedido="Aberto", Atrasado="S",
                 _StatusPedidoSap="Fechado", _Faturamento="entrega_futura", _Remessa="nenhuma",
                 _FaturadoEm="2026-10-07")
    monkeypatch.setattr(apimod.sit_ped_hana, 'fetch_status_pedidos',
                        lambda *, recarregar=False: [dict(r) for r in LOTE] + [dict(linha)])
    b = client.get('/pedidos/84464/situacao').get_json()
    assert b['fonte'] == 'view' and b['status_pedido'] == 'Aberto'
    assert b['aviso']['tipo'] == 'entrega_futura'
    assert (b['faturamento'], b['remessa'], b['faturado_em']) == ('entrega_futura', 'nenhuma', '2026-10-07')
    p = b['pedido']
    assert p['status_pedido'] == 'Aberto' and p['atrasado'] is True    # open again: the SAP flag counts
    assert p['financeiro'] == 'Liberado'                                # real stages from the view
    lista = client.get('/pedidos/situacao?status=aberto').get_json()
    assert 84464 in [x['doc_num'] for x in lista['pedidos']]
    assert [x for x in lista['pedidos'] if x['doc_num'] == 84464][0]['remessa'] == 'nenhuma'


# --- controle de montagem (web PLANO_CONTROLE_MONTAGEM F6b) --------------------

class _Base:
    def __init__(self, dados: list | Exception) -> None:
        self.dados = dados

    def table(self, _n: str) -> _Base:
        return self

    def select(self, _c: str) -> _Base:
        return self

    def eq(self, _c: str, _v: Any) -> _Base:
        return self

    def in_(self, _c: str, _v: Any) -> _Base:
        return self

    def limit(self, _n: int) -> _Base:
        return self

    def execute(self) -> Any:
        if isinstance(self.dados, Exception):
            raise self.dados
        return type("R", (), {"data": self.dados})()


_CM = {"doc_entry": 2, "doc_num": 84260, "inicio_montagem": "2026-11-03", "fim_montagem": "2026-11-05",
       "obs_processo": "Equipe de 3", "atualizado_em": "2026-10-21T14:45:20+00:00"}


def test_situacao_traz_o_controle_de_montagem(client, monkeypatch):
    monkeypatch.setattr(apimod, '_supabase', lambda: _Base([_CM]))
    b = client.get('/pedidos/84260/situacao').get_json()
    assert b['controle_montagem'] == {"inicio_montagem": "2026-11-03", "fim_montagem": "2026-11-05",
                                      "fim_fonte": "orcaview", "obs_processo": "Equipe de 3",
                                      "atualizado_em": "2026-10-21T14:45:20+00:00"}
    # also with ?campos=resumo: the block lives at the top, not inside `pedido`
    resumo = client.get('/pedidos/84260/situacao?campos=resumo').get_json()
    assert resumo['controle_montagem']['obs_processo'] == "Equipe de 3"


def test_base_fora_controle_null_e_a_situacao_responde(client, monkeypatch):
    monkeypatch.setattr(apimod, '_supabase', lambda: _Base(RuntimeError("down")))
    r = client.get('/pedidos/84260/situacao')
    assert r.status_code == 200 and r.get_json()['controle_montagem'] is None


def test_tipo_2_com_previsao_o_fim_vem_dela(client, monkeypatch):
    monkeypatch.setattr(hana, 'fetch_status_pedidos',
                        lambda *a, **k: [_row(DocEntry=2, DocNum=84260, MontagemCod="2")])
    hana.limpar_cache()
    monkeypatch.setattr(apimod, '_supabase', lambda: _Base([_CM]))
    monkeypatch.setattr(hana, 'fetch_previsao_montagem', lambda de: {"tem_previsao": True, "conclusao": "2026-11-20"})
    b = client.get('/pedidos/84260/situacao').get_json()['controle_montagem']
    assert b['fim_montagem'] == "2026-11-20" and b['fim_fonte'] == "previsao"
    # SAP down on a type-2 order: the end date cannot be affirmed
    def _cai(de):
        raise hana.SAPIndisponivel("down")
    monkeypatch.setattr(hana, 'fetch_previsao_montagem', _cai)
    hana.limpar_cache()
    assert client.get('/pedidos/84260/situacao').get_json()['controle_montagem'] is None


def test_pedido_fechado_tambem_traz_o_controle(client, monkeypatch):
    # third-party assembly ends after the invoice, when the order is already closed
    monkeypatch.setattr(apimod, 'consultar_status_pedido',
                        lambda n: _ordr(pedido_status='Fechado', doc_entry=2))
    monkeypatch.setattr(apimod, '_supabase', lambda: _Base([_CM]))
    b = client.get('/pedidos/84282/situacao').get_json()
    assert b['fonte'] == 'ordr'
    assert 'controle_montagem' in b


class _BaseOrdenada(_Base):
    def order(self, _c: str, desc: bool = False) -> _Base:
        return self


_AUT = {"momento": "2026-12-01T14:34:29+00:00", "pessoa": "Paulo Victor (WhatsApp)", "resultado": "ok",
        "mudancas": [{"campo": "autorizacao_producao", "depois": "S"}],
        "detalhe": {"aprovador": "Paulo Victor", "pedido_por": "Marcelo Miranda",
                    "pedido_em": "2026-12-01T11:33:00-03:00", "motivo": "teste", "canal": "WhatsApp da Mira"}}


def test_situacao_traz_quem_liberou_a_producao(client, monkeypatch):
    monkeypatch.setattr(hana, 'fetch_status_pedidos',
                        lambda *a, **k: [_row(DocEntry=2, DocNum=84260, AutorizacaoProducao="S")])
    hana.limpar_cache()
    monkeypatch.setattr(apimod, '_supabase', lambda: _BaseOrdenada([_AUT]))
    b = client.get('/pedidos/84260/situacao').get_json()
    assert b['pedido']['autorizacao_producao'] == "S"
    assert b['autorizacao_producao_detalhe']['autorizado_por'] == "Paulo Victor"
    assert b['autorizacao_producao_detalhe']['respondido_em'] == "2026-12-01T11:34:29-03:00"
    # also with ?campos=resumo: the block lives at the top, not inside `pedido`
    resumo = client.get('/pedidos/84260/situacao?campos=resumo').get_json()
    assert resumo['autorizacao_producao_detalhe']['motivo'] == "teste"


def test_sem_autorizacao_o_bloco_e_null_e_a_base_nem_e_lida(client, monkeypatch):
    monkeypatch.setattr(apimod, '_supabase', lambda: (_ for _ in ()).throw(AssertionError("não devia ler")))
    r = client.get('/pedidos/84260/situacao')
    assert r.status_code == 200 and r.get_json()['autorizacao_producao_detalhe'] is None
