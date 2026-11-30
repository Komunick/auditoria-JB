"""Antecipacao total (ST com MVA) na aba 11 — spec 030.

Tres camadas no mesmo script: a conta e a tabela de MVA (nucleo), a
modalidade por item, os totais e a migracao (banco) e as rotas com as
permissoes (web). O exemplo conferido e' o que a equipe fiscal mandou na
resposta a P-09: R$ 1.000,00 + R$ 50,00 de frete, MVA 40%, 12% e 20,5%.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from datetime import date
from decimal import Decimal as D

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

_TMP = tempfile.mkdtemp(prefix="auditoria_antecipacao_total_")
os.environ["AUDITORIA_WEB_DADOS"] = os.path.join(_TMP, "web")

from fastapi.testclient import TestClient  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

from auditoria_fiscal.core import antecipacao_ba as ab  # noqa: E402
from auditoria_fiscal.core.antecipacao_nfe import ler_nfe  # noqa: E402
from auditoria_fiscal.ferramentas.antecipacao_store import (  # noqa: E402
    AntecipacaoStore)
from auditoria_fiscal.web.servidor import criar_app  # noqa: E402

import nfe_sintetica as fab  # noqa: E402

API = "/api/antecipacao"
QUEM = {"usuario_id": 7, "usuario_login": "ana"}
METODO = ab.METODO_DIFERENCA_ALIQUOTAS
DIA = date(2026, 10, 5)
MVA_40 = {"ncm": "2202", "cest": "", "descricao": "Refrigerantes (fictício)",
          "percentual": "40", "vigencia_inicio": "01/01/2026",
          "base_legal": "Anexo 1 do RICMS/BA (exemplo de teste)"}


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def codigo(funcao, *args, **kwargs) -> str | None:
    try:
        funcao(*args, **kwargs)
    except ab.ErroAntecipacao as exc:
        return exc.codigo
    return None


def nota_do_fiscal(numero: int = 1, **extras) -> bytes:
    """A nota do exemplo: produto 1.000,00 + frete 50,00, ICMS a 12% (126,00)."""
    return fab.xml_nfe([fab.item("1000.00", prod_extras="<vFrete>50.00</vFrete>", p_icms="12.00",
                                 v_icms="126.00", ncm="22021000", **extras)],
                       uf="GO", numero=numero)


# ----------------------------------------------------------------------
# Nucleo

def nucleo() -> None:
    # CA-01: o exemplo do Fiscal, linha por linha.
    c = ab.calcular_total(D("1050"), D("126"), D("20.5"), D("40"),
                          aliquota_interestadual=D("12"))
    checar((c.mva_ajustada, c.mva_aplicada, c.base_calculo, c.icms_interno,
            c.credito, c.a_recolher)
           == (D("54.97"), D("54.97"), D("1627.17"), D("333.57"), D("126.00"),
               D("207.57")), c)
    # A base usa a MVA ajustada SEM arredondar: com 54,97% daria 1.627,19.
    checar(ab.arredondar(D("1050") * (1 + D("54.97") / 100)) == D("1627.19"),
           "controle: com a MVA arredondada a base seria outra")
    exata = ab.mva_ajustada(D("40"), D("12"), D("20.5"))
    checar(D("54.9685") < exata < D("54.9686"), exata)

    # CA-02: sem ajustar, vale a MVA como informada.
    c = ab.calcular_total(D("1050"), D("126"), D("20.5"), D("40"), ajustar=False)
    checar((c.mva_ajustada, c.mva_aplicada, c.base_calculo, c.icms_interno,
            c.a_recolher)
           == (None, D("40.00"), D("1470.00"), D("301.35"), D("175.35")), c)
    # Outras aliquotas de origem mudam o ajuste (formula do art. 289, par. 14).
    checar(ab.arredondar(ab.mva_ajustada(D("40"), D("7"), D("20.5"))) == D("63.77"),
           "7%")
    checar(ab.arredondar(ab.mva_ajustada(D("40"), D("4"), D("20.5"))) == D("69.06"),
           "4%")
    # Meio centavo para cima no resultado.
    c = ab.calcular_total(D("0.10"), D("0"), D("20.5"), D("22"), ajustar=False)
    checar(c.base_calculo == D("0.12") and c.icms_interno == D("0.03"), c)

    checar(codigo(ab.calcular_total, D("100"), D("0"), D("20.5"), D("40"))
           == ab.P_SEM_ALIQUOTA_INTERESTADUAL, "ajuste sem aliquota interestadual")
    checar(codigo(ab.calcular_total, D("100"), D("0"), D("20.5"), D("0"),
                  ajustar=False) == "MVA_INVALIDA", "MVA zero")
    checar(codigo(ab.mva_ajustada, D("40"), D("12"), D("100"))
           == "ALIQUOTA_INVALIDA", "interna de 100%")

    # Linha da tabela de MVA.
    limpa = ab.validar_mva(MVA_40)
    checar(limpa["ncm"] == "2202" and limpa["cest"] == ""
           and limpa["percentual"] == "40"
           and limpa["vigencia_inicio"] == "2026-01-01", limpa)
    for campo, valor, esperado in (
            ("ncm", "123", "NCM_INVALIDO"), ("cest", "12345", "CEST_INVALIDO"),
            ("percentual", "0", "PERCENTUAL_INVALIDO"),
            ("percentual", "", "PERCENTUAL_INVALIDO"),
            ("percentual", "-5", "PERCENTUAL_INVALIDO"),
            ("vigencia_inicio", "", "VIGENCIA_INVALIDA"),
            ("base_legal", " ", "BASE_LEGAL_OBRIGATORIA")):
        checar(codigo(ab.validar_mva, {**MVA_40, campo: valor}) == esperado,
               (campo, valor))
    checar(codigo(ab.validar_mva, {**MVA_40, "ncm": "", "cest": ""})
           == "ALCANCE_OBRIGATORIO", "sem alcance")
    checar(codigo(ab.validar_mva, {**MVA_40, "vigencia_fim": "31/12/2025"})
           == "VIGENCIA_INVALIDA", "fim antes do inicio")
    checar(ab.mva_do_item("") is None and ab.mva_do_item(None) is None, "vazio")
    checar(ab.mva_do_item("35,5") == D("35.5"), "virgula")
    checar(codigo(ab.mva_do_item, "abc") == "MVA_INVALIDA"
           and codigo(ab.mva_do_item, "0") == "MVA_INVALIDA", "MVA do item")

    # CA-04: CEST vence NCM; NCM mais longo vence o curto; vigencia recente.
    def linha(ncm, cest, percentual, inicio="2026-01-01", fim=""):
        return {"ncm": ncm, "cest": cest, "percentual": percentual,
                "vigencia_inicio": inicio, "vigencia_fim": fim,
                "base_legal": "x"}
    tabela = ab.TabelaMva([
        linha("22", "", "10"), linha("2202", "", "40"),
        linha("220210", "", "45"), linha("", "0300700", "70"),
        linha("2202", "0300800", "80"),
        linha("2203", "", "30", fim="2026-06-30"),
        linha("2203", "", "33", inicio="2026-07-01")])
    checar(tabela.buscar("22021000", "", DIA)["percentual"] == "45", "NCM mais longo")
    checar(tabela.buscar("22029900", "", DIA)["percentual"] == "40", "prefixo 2202")
    checar(tabela.buscar("22090000", "", DIA)["percentual"] == "10", "prefixo 22")
    checar(tabela.buscar("22021000", "0300700", DIA)["percentual"] == "70",
           "CEST vence o NCM")
    checar(tabela.buscar("22021000", "0300800", DIA)["percentual"] == "80",
           "CEST + NCM")
    checar(tabela.buscar("19051000", "0300800", DIA) is None,
           "linha com CEST e NCM exige os dois")
    checar(tabela.buscar("19051000", "", DIA) is None, "produto fora da tabela")
    checar(tabela.buscar("22030000", "", date(2026, 6, 30))["percentual"] == "30"
           and tabela.buscar("22030000", "", date(2026, 7, 1))["percentual"] == "33"
           and tabela.buscar("22030000", "", date(2025, 12, 31)) is None, "vigencia")

    # Item pela nota do exemplo.
    nota = ler_nfe(nota_do_fiscal())
    aliquotas = ab.TabelaAliquotas([
        {"tipo": l["tipo"], "uf": l["uf"], "ncm": l["ncm"],
         "percentual": l["percentual"], "vigencia_inicio": l["vigencia_inicio"],
         "vigencia_fim": "", "base_legal": l["base_legal"]}
        for l in ab.aliquotas_iniciais()])
    parametros = ab.validar_parametros(METODO, True)
    mvas = ab.TabelaMva([ab.validar_mva(MVA_40)])

    def avaliar(**kw):
        return ab.avaliar_item(nota.itens[0], nota, parametros, aliquotas,
                               "revenda", ab.REGIME_SIMPLES, **kw)

    r = avaliar(modalidade=ab.MODALIDADE_TOTAL, tabela_mva=mvas)
    m = r["memoria"]
    checar(r["a_recolher"] == D("207.57") and not r["pendencias"], r)
    checar((m["modalidade"], m["metodo"], m["valor_operacao"], m["credito"],
            m["mva_original"], m["mva_ajustada"], m["mva_aplicada"],
            m["base_calculo"], m["icms_interno"], m["a_recolher"],
            m["mva_origem"], m["mva_ajuste"])
           == ("total", ab.CONTA_TOTAL, "1050.00", "126.00", "40", "54.97",
               "54.97", "1627.17", "333.57", "207.57", "tabela", True), m)
    checar(m["mva_base_legal"] == MVA_40["base_legal"], m)
    checar(m["comparativos"] == [{"metodo": ab.MVA_SEM_AJUSTE,
                                  "a_recolher": "175.35"}], m["comparativos"])
    checar(ab.decisao_automatica(r["pendencias"], r["a_recolher"])
           == ab.DECISAO_CALCULAR, "item limpo e' proposto")

    r = avaliar(modalidade=ab.MODALIDADE_TOTAL, tabela_mva=mvas, mva_ajustar=False)
    checar(r["a_recolher"] == D("175.35")
           and r["memoria"]["mva_ajustada"] is None
           and r["memoria"]["comparativos"] == [{"metodo": ab.MVA_AJUSTADA,
                                                 "a_recolher": "207.57"}], r)

    # A MVA do item vence a da tabela e vira aviso.
    r = avaliar(modalidade=ab.MODALIDADE_TOTAL, tabela_mva=mvas,
                mva_informada=D("50"), mva_ajustar=False)
    checar(r["a_recolher"] == D("196.88")       # 1050 x 1,5 x 20,5% - 126
           and r["memoria"]["mva_origem"] == "informada"
           and [p["codigo"] for p in r["pendencias"]] == [ab.P_MVA_INFORMADA]
           and r["pendencias"][0]["tipo"] == ab.AVISO, r)

    # CA-03: sem MVA nao ha valor (nao zero) nem decisao.
    r = avaliar(modalidade=ab.MODALIDADE_TOTAL, tabela_mva=ab.TabelaMva([]))
    checar(r["a_recolher"] is None and r["memoria"]["a_recolher"] is None
           and [p["codigo"] for p in r["pendencias"]] == [ab.P_SEM_MVA]
           and ab.impede_calculo(r["pendencias"])
           and ab.decisao_automatica(r["pendencias"], r["a_recolher"]) == "", r)

    # CA-10: fora da antecipacao total nada muda; o produto na tabela so avisa.
    antes = ab.avaliar_item(nota.itens[0], nota, parametros, aliquotas,
                            "revenda", ab.REGIME_SIMPLES)
    r = avaliar(tabela_mva=mvas)
    checar(r["a_recolher"] == antes["a_recolher"] == D("98.79"),   # (1050 - 126) / 0,795 x 8,5%
           r["a_recolher"])
    checar([p["codigo"] for p in r["pendencias"]] == [ab.P_NA_TABELA_MVA]
           and r["pendencias"][0]["tipo"] == ab.AVISO
           and r["memoria"]["modalidade"] == "" and r["memoria"]["mva_aplicada"] is None,
           r["pendencias"])
    checar(not antes["pendencias"], antes["pendencias"])

    # CA-05: ST ja indicada na nota pede decisao tambem na antecipacao total.
    com_st = ler_nfe(fab.xml_nfe([fab.item(
        "1000.00", prod_extras="<vFrete>50.00</vFrete>", grupo="ICMS10", cst="10", p_icms="12.00",
        v_icms="126.00", ncm="22021000")], uf="GO", numero=2))
    r = ab.avaliar_item(com_st.itens[0], com_st, parametros, aliquotas, "revenda",
                        ab.REGIME_SIMPLES, modalidade=ab.MODALIDADE_TOTAL,
                        tabela_mva=mvas)
    checar([p["codigo"] for p in r["pendencias"]] == [ab.P_ST_NA_NOTA]
           and ab.pede_decisao(r["pendencias"]) and r["a_recolher"] == D("207.57")
           and ab.decisao_automatica(r["pendencias"], r["a_recolher"]) == "", r)

    # Sem destaque: credito presumido arredondado e aliquota de referencia no ajuste.
    sem_destaque = ler_nfe(fab.xml_nfe([fab.item(
        "1000.00", prod_extras="<vFrete>50.00</vFrete>", grupo="ICMSSN102", cst="102",
        ncm="22021000")], uf="GO", numero=3, crt="1"))
    r = ab.avaliar_item(sem_destaque.itens[0], sem_destaque, parametros, aliquotas,
                        "revenda", ab.REGIME_SIMPLES,
                        modalidade=ab.MODALIDADE_TOTAL, tabela_mva=mvas)
    checar(r["a_recolher"] == D("207.57") and r["memoria"]["tipo_credito"] == "calculado",
           r)
    # O ajuste usa a aliquota DESTACADA na nota, nao a de referencia da UF
    # (GO seria 12%; a nota destaca 7%).
    a_sete = ler_nfe(fab.xml_nfe([fab.item(
        "1000.00", prod_extras="<vFrete>50.00</vFrete>", p_icms="7.00",
        v_icms="73.50", ncm="22021000")], uf="GO", numero=4))
    r = ab.avaliar_item(a_sete.itens[0], a_sete, parametros, aliquotas, "revenda",
                        ab.REGIME_SIMPLES, modalidade=ab.MODALIDADE_TOTAL,
                        tabela_mva=mvas)
    checar(r["memoria"]["mva_ajustada"] == "63.77"
           and r["a_recolher"] == D("279.02"),    # 1050 x 1,637735... x 20,5% - 73,50
           r["memoria"])
    # O metodo da nota nao vale para a ST: sem aviso de metodo por regime.
    outro_metodo = ab.validar_parametros(ab.METODO_POR_DENTRO, True)
    r = ab.avaliar_item(nota.itens[0], nota, outro_metodo, aliquotas, "revenda",
                        ab.REGIME_SIMPLES, modalidade=ab.MODALIDADE_TOTAL,
                        tabela_mva=mvas)
    checar(r["a_recolher"] == D("207.57")
           and ab.P_METODO_REGIME not in [p["codigo"] for p in r["pendencias"]], r)
    checar(codigo(ab.avaliar_item, nota.itens[0], nota, parametros, aliquotas,
                  "revenda", "", modalidade="inventada") == "MODALIDADE_INVALIDA",
           "modalidade desconhecida")
    checar(ab.CODIGOS_RECEITA["parcial"]["codigo"] == "2175"
           and ab.CODIGOS_RECEITA["total"]["codigo"] == "1145", "codigos de receita")


# ----------------------------------------------------------------------
# Banco

def banco() -> None:
    caminho = os.path.join(_TMP, "total.db")
    store = AntecipacaoStore(caminho)
    checar(store.mvas() == [], "a tabela de MVA nasce vazia")
    # Antecipacao parcial: a reducao simulada so incide sobre ela (spec 032).
    parametros = ab.validar_parametros(ab.METODO_PARCIAL, True)

    def importar(xml: bytes) -> dict:
        return store.importar(ler_nfe(xml), sha256="0" * 64, parametros=parametros,
                              finalidade="revenda", **QUEM)

    # Nota com dois itens: um de ST (2202) e um comum.
    r = importar(fab.xml_nfe([
        fab.item("1000.00", prod_extras="<vFrete>50.00</vFrete>", p_icms="12.00", v_icms="126.00",
                 ncm="22021000"),
        fab.item("1000.00", p_icms="12.00", v_icms="120.00", ncm="19051000")],
        uf="GO", numero=10))
    nota_id = r["nota_id"]
    d = store.detalhar(nota_id)
    st, comum = d["itens"]
    parcial_st = st["a_recolher"]
    checar(st["modalidade"] == "" and st["mva_ajustar"] == 1
           and st["mva_informada"] is None, st)

    # Total sem MVA cadastrada: sem valor e sem decisao.
    d = store.alterar_itens(nota_id, [st["id"]], modalidade="total",
                            revision=d["revision"], **QUEM)
    st = d["itens"][0]
    checar(st["a_recolher"] is None and st["decisao"] == ""
           and [p["codigo"] for p in st["pendencias"]] == [ab.P_SEM_MVA]
           and d["pendentes"] == 1, st)
    checar(d["itens"][1]["a_recolher"] == comum["a_recolher"],
           "o outro item nao muda")

    # Cadastra a MVA: a nota em revisao so muda quando alguem recalcula.
    store.criar_mva(MVA_40, **QUEM)
    d = store.alterar_itens(nota_id, [st["id"]], modalidade="total",
                            revision=d["revision"], **QUEM)
    st = d["itens"][0]
    checar(st["a_recolher"] == 20757 and st["decisao"] == "calcular"
           and st["decisao_origem"] == "automatica"
           and st["memoria"]["mva_aplicada"] == "54.97", st)
    checar(d["a_recolher"] == 20757 + comum["a_recolher"], d["a_recolher"])
    evento = d["eventos"][-1]
    checar(evento["tipo"] == "itens_alterados"
           and "modalidade=total (MVA da tabela, ajustada)" in evento["detalhe"],
           evento)

    # MVA informada, sem ajuste.
    d = store.alterar_itens(nota_id, [st["id"]], modalidade="total", mva="50",
                            mva_ajustar=False, revision=d["revision"], **QUEM)
    st = d["itens"][0]
    checar(st["a_recolher"] == 19688 and st["mva_informada"] == "50"
           and st["mva_ajustar"] == 0, st)
    checar("MVA 50% informada, sem ajuste" in d["eventos"][-1]["detalhe"],
           d["eventos"][-1])
    # Voltar a parcial limpa a MVA do item e devolve o valor antigo.
    d = store.alterar_itens(nota_id, [st["id"]], modalidade="",
                            revision=d["revision"], **QUEM)
    st = d["itens"][0]
    checar(st["a_recolher"] == parcial_st and st["mva_informada"] is None
           and st["mva_ajustar"] == 1 and st["modalidade"] == "", st)
    checar([p["codigo"] for p in st["pendencias"]] == [ab.P_NA_TABELA_MVA],
           st["pendencias"])

    # Entradas invalidas.
    def alterar(**kw):
        return store.alterar_itens(nota_id, [st["id"]], revision=d["revision"],
                                   **kw, **QUEM)
    checar(codigo(alterar, modalidade="outra") == "MODALIDADE_INVALIDA", "modalidade")
    checar(codigo(alterar, modalidade="total", mva="abc") == "MVA_INVALIDA", "MVA")
    checar(codigo(alterar, mva="40") == "MODALIDADE_INVALIDA", "MVA sem modalidade")
    checar(codigo(alterar, mva_ajustar=False) == "MODALIDADE_INVALIDA",
           "ajuste sem modalidade")

    # CA-08 e CA-06: totais separados; nota aprovada nao muda com a tabela.
    d = store.alterar_itens(nota_id, [st["id"]], modalidade="total",
                            revision=d["revision"], **QUEM)
    store.definir_regime(fab.CNPJ_DEST, ab.REGIME_SIMPLES, credenciada=True, **QUEM)
    d = store.detalhar(nota_id)
    d = store.aprovar(nota_id, revision=d["revision"], **QUEM)
    linha = store.resumo()[0]
    valor_comum = comum["a_recolher"]
    checar(linha["aprovado"] == 20757 + valor_comum
           and linha["aprovado_total_st"] == 20757
           and linha["aprovado_parcial"] == valor_comum == 8500
           and linha["aprovado_difal"] == 0, linha)
    reducao = ab.centavos(ab.reducao_simulada(ab.de_centavos(valor_comum), D("20")))
    checar(linha["reducao_simulada"] == reducao
           and linha["aprovado_com_reducao"] == linha["aprovado"] - reducao,
           f"a reducao nao alcanca a antecipacao total: {linha}")

    # CA-07: nova vigencia encerra a anterior; valor e exclusao travados.
    novo_id = store.criar_mva({**MVA_40, "percentual": "60",
                               "vigencia_inicio": "01/11/2026"}, **QUEM)
    linhas = {l["percentual"]: l for l in store.mvas()}
    checar(linhas["40"]["vigencia_fim"] == "2026-10-31"
           and linhas["40"]["encerrada_por_login"] == "ana"
           and linhas["60"]["vigencia_fim"] == "", linhas)
    checar(codigo(store.criar_mva, {**MVA_40, "percentual": "41",
                                    "vigencia_inicio": "01/02/2026"}, **QUEM)
           == "VIGENCIA_SOBREPOSTA", "sobreposicao")
    for comando in ("UPDATE mva SET percentual='99'", "DELETE FROM mva",
                    "UPDATE mva SET ncm='1'"):
        try:
            store._conn.execute(comando)
            checar(False, f"deveria recusar: {comando}")
        except sqlite3.IntegrityError as exc:
            checar("MVA" in str(exc), exc)
    encerrada = store.encerrar_mva(novo_id, "30/11/2026", **QUEM)
    checar(encerrada["vigencia_fim"] == "2026-11-30", encerrada)
    checar(codigo(store.encerrar_mva, novo_id, "31/12/2026", **QUEM)
           == "JA_ENCERRADA", "encerrar duas vezes")
    tipos = [e["tipo"] for e in store.eventos_gerais()]
    checar(tipos.count("mva_criada") == 2 and "mva_encerrada" in tipos, tipos)
    # A nota aprovada guarda a conta feita com a MVA de 40%.
    checar(store.detalhar(nota_id)["itens"][0]["a_recolher"] == 20757
           and store.resumo()[0]["aprovado_total_st"] == 20757,
           "nota aprovada nao muda com a tabela")
    # Reaberta, ela e' reconferida: a nota de outubro continua na MVA de 40%.
    d = store.detalhar(nota_id)
    d = store.reabrir(nota_id, "Conferir a MVA", revision=d["revision"], **QUEM)
    d = store.aprovar(nota_id, revision=d["revision"], **QUEM)
    checar(d["itens"][0]["a_recolher"] == 20757, "vigencia pela data da nota")
    # Nota de novembro, depois de a vigencia de 60% entrar: usa 60%.
    r = importar(fab.xml_nfe([fab.item(
        "1000.00", prod_extras="<vFrete>50.00</vFrete>", p_icms="12.00", v_icms="126.00",
        ncm="22021000")], uf="GO", numero=11, data="2026-11-10"))
    d = store.detalhar(r["nota_id"])
    d = store.alterar_itens(r["nota_id"], [d["itens"][0]["id"]], modalidade="total",
                            revision=d["revision"], **QUEM)
    checar(d["itens"][0]["memoria"]["mva_original"] == "60"
           # 1,60 x 0,88 / 0,795 = 1,771069...; 1050 x 1,771069 x 20,5% - 126
           and d["itens"][0]["a_recolher"] == 25522,
           d["itens"][0]["memoria"])
    store.fechar()

    # CA-11: banco antigo (sem as colunas e sem a tabela) abre e migra.
    conn = sqlite3.connect(caminho)
    for coluna in ("modalidade", "mva_informada", "mva_ajustar"):
        conn.execute(f"ALTER TABLE item DROP COLUMN {coluna}")
    conn.execute("DROP TABLE mva")
    conn.execute("PRAGMA user_version=3")
    conn.commit()
    conn.close()
    migrado = AntecipacaoStore(caminho)
    item = migrado.detalhar(nota_id)["itens"][0]
    checar(item["modalidade"] == "" and item["mva_ajustar"] == 1
           and item["mva_informada"] is None and item["a_recolher"] == 20757
           and migrado.mvas() == []
           and migrado._conn.execute("PRAGMA user_version").fetchone()[0] == 4,
           "migracao do schema 3")
    migrado.fechar()


# ----------------------------------------------------------------------
# Web

def web() -> None:
    app = criar_app()
    adm = TestClient(app)
    checar(adm.post("/api/bootstrap", json={
        "usuario": "weslley", "nome": "Weslley", "senha": "segredo1"}
    ).status_code == 200, "bootstrap")
    r = adm.post("/api/admin/usuarios", json={
        "usuario": "ana", "nome": "Ana", "senha": "segredo2", "admin": False,
        "permissoes": ["aba.antecipacao", "antecipacao.importar",
                       "antecipacao.revisar", "antecipacao.exportar"]})
    checar(r.status_code == 200, r.text[:160])
    ana = TestClient(app)
    checar(ana.post("/api/login", json={"usuario": "ana", "senha": "segredo2"}
                    ).status_code == 200, "login")

    catalogo = ana.get(f"{API}/catalogo").json()
    checar(catalogo["modalidades"] == [
        {"chave": "", "rotulo": "Conforme a nota"},
        {"chave": "parcial", "rotulo": "Antecipação parcial"},
        {"chave": "difal", "rotulo": "DIFAL"},
        {"chave": "total", "rotulo": "Antecipação total (ST com MVA)"}],
        catalogo["modalidades"])
    checar([(c["modalidade"], c["codigo"]) for c in catalogo["codigos_receita"]]
           == [("parcial", "2175"), ("total", "1145")], catalogo["codigos_receita"])

    # CA-09: quem revisa nao mexe na tabela de MVA; a tentativa fica na trilha.
    checar(ana.get(f"{API}/mva").json() == {"itens": []}, "tabela vazia")
    r = ana.post(f"{API}/mva", json=MVA_40)
    checar(r.status_code == 403, f"revisor cadastrando MVA: {r.status_code}")
    checar(TestClient(app).get(f"{API}/mva").status_code == 401, "sem login")
    r = adm.post(f"{API}/mva", json={**MVA_40, "percentual": ""})
    checar(r.status_code == 422
           and r.json()["detail"]["code"] == "PERCENTUAL_INVALIDO", r.text)
    r = adm.post(f"{API}/mva", json=MVA_40)
    checar(r.status_code == 200, r.text)
    mva_id = r.json()["id"]
    linha = ana.get(f"{API}/mva").json()["itens"][0]
    checar(linha["ncm"] == "2202" and linha["percentual"] == "40"
           and linha["criada_por"] == "weslley" and linha["vigencia_fim"] == "",
           linha)
    r = adm.post(f"{API}/mva", json=MVA_40)
    checar(r.status_code == 409
           and r.json()["detail"]["code"] == "VIGENCIA_SOBREPOSTA", r.text)

    r = ana.post(f"{API}/importar", data={"metodo": METODO, "finalidade": "revenda",
                                          "presuncao": "1"},
                 files=[("arquivos", ("fiscal.xml", nota_do_fiscal(), "text/xml"))])
    checar(r.status_code == 200 and r.json()["contagem"] == {"importada": 1}, r.text)
    nota_id = r.json()["itens"][0]["nota_id"]
    d = ana.get(f"{API}/notas/{nota_id}").json()
    item = d["lista_itens"][0]
    checar(item["modalidade"] == "" and item["a_recolher"]["centavos"] == 9879
           and any(p["codigo"] == ab.P_NA_TABELA_MVA for p in item["pendencias"]),
           item)

    # O exemplo do Fiscal pela tela.
    r = ana.put(f"{API}/notas/{nota_id}/itens", json={
        "revision": d["revision"], "item_ids": [item["id"]], "modalidade": "total"})
    checar(r.status_code == 200, r.text)
    d = r.json()
    item = d["lista_itens"][0]
    m = item["memoria"]
    checar(item["modalidade"] == "total"
           and item["modalidade_rotulo"] == "Antecipação total (ST com MVA)"
           and item["a_recolher"]["centavos"] == 20757
           and (m["mva_original"], m["mva_ajustada"], m["base_calculo"],
                m["icms_interno"], m["credito"])
           == ("40", "54.97", "1627.17", "333.57", "126.00"), item)
    checar(d["a_recolher"]["centavos"] == 20757, d["a_recolher"])

    r = ana.put(f"{API}/notas/{nota_id}/itens", json={
        "revision": d["revision"], "item_ids": [item["id"]], "modalidade": "total",
        "mva": "abc"})
    checar(r.status_code == 422 and r.json()["detail"]["code"] == "MVA_INVALIDA",
           r.text)
    r = ana.put(f"{API}/notas/{nota_id}/itens", json={
        "revision": d["revision"], "item_ids": [item["id"]], "modalidade": "x"})
    checar(r.status_code == 422, r.text)
    r = ana.put(f"{API}/notas/{nota_id}/itens", json={
        "revision": d["revision"], "item_ids": [item["id"]], "modalidade": "total",
        "mva": "40", "mva_ajustar": False})
    d = r.json()
    checar(r.status_code == 200
           and d["lista_itens"][0]["a_recolher"]["centavos"] == 17535
           and d["lista_itens"][0]["mva_informada"] == "40"
           and d["lista_itens"][0]["mva_ajustar"] is False, r.text[:300])
    r = ana.put(f"{API}/notas/{nota_id}/itens", json={
        "revision": d["revision"], "item_ids": [item["id"]], "modalidade": "total"})
    d = r.json()
    checar(d["lista_itens"][0]["a_recolher"]["centavos"] == 20757, "volta ao exemplo")

    # Aprovada, entra no total da antecipacao total; a tabela nao mexe nela.
    adm.put(f"{API}/empresas/{fab.CNPJ_DEST}", json={
        "regime": ab.REGIME_SIMPLES, "credenciada": True})
    d = adm.get(f"{API}/notas/{nota_id}").json()
    r = adm.post(f"{API}/notas/{nota_id}/aprovar", json={"revision": d["revision"]})
    checar(r.status_code == 200 and r.json()["estado"] == "aprovada", r.text)
    total = ana.get(f"{API}/resumo").json()["itens"][0]
    checar(total["aprovado"]["centavos"] == 20757
           and total["aprovado_total_st"]["centavos"] == 20757
           and total["aprovado_parcial"]["centavos"] == 0
           and total["reducao_simulada"] is None,
           f"a reducao nao alcanca a antecipacao total: {total}")
    r = adm.post(f"{API}/mva/{mva_id}/encerrar", json={"vigencia_fim": "01/10/2026"})
    checar(r.status_code == 200 and r.json()["vigencia_fim"] == "2026-10-01", r.text)
    checar(adm.post(f"{API}/mva/{mva_id}/encerrar",
                    json={"vigencia_fim": "02/10/2026"}).status_code == 409,
           "encerrar duas vezes")
    checar(ana.get(f"{API}/resumo").json()["itens"][0]["aprovado_total_st"]["centavos"]
           == 20757, "nota aprovada nao muda")
    r = ana.put(f"{API}/notas/{nota_id}/itens", json={
        "revision": r.json().get("revision", 0), "item_ids": [item["id"]],
        "modalidade": ""})
    checar(r.status_code == 409, f"nota aprovada nao aceita mudanca: {r.status_code}")

    # Planilha: modalidade, MVA e o total separado.
    r = ana.post(f"{API}/exportar")
    checar(r.status_code == 200, r.status_code)
    caminho = os.path.join(_TMP, "apuracao.xlsx")
    with open(caminho, "wb") as arq:
        arq.write(r.content)
    livro = load_workbook(caminho)
    itens = livro["Itens"]
    cabecalho = [c.value for c in itens[1]]
    linha = {cabecalho[i]: c.value for i, c in enumerate(itens[2])}
    checar(linha["Modalidade"] == "Antecipação total (ST com MVA)"
           and linha["Método"] == "Antecipação total (ST com MVA)"
           and abs(linha["MVA original"] - 0.40) < 1e-9
           and abs(linha["MVA aplicada"] - 0.5497) < 1e-9
           and abs(linha["Base de cálculo"] - 1627.17) < 1e-9
           and abs(linha["A recolher"] - 207.57) < 1e-9
           and linha["Pelos outros métodos"] == "Com a MVA sem ajuste: R$ 175,35",
           linha)
    totais = livro["Totais"]
    cabecalho = [c.value for c in totais[1]]
    linha = {cabecalho[i]: c.value for i, c in enumerate(totais[2])}
    checar(abs(linha["Antecipação total (aprovado)"] - 207.57) < 1e-9
           and abs(linha["Antecipação parcial (aprovado)"]) < 1e-9
           and abs(linha["DIFAL (aprovado)"]) < 1e-9, linha)
    meta = {l[0].value: l[1].value for l in livro["Metadados"].iter_rows(min_row=2)}
    checar("1145" in meta["Antecipação total"] and "2175" in meta["Antecipação total"],
           meta)

    # Trilha de uso e tela.
    historico = adm.get("/api/admin/historico", params={"limite": 300}).json()["itens"]
    checar(any(e["acao"] == "antecipacao.configurar" and e["resultado"] == "negado"
               and e["usuario"] == "ana" for e in historico),
           "a tentativa negada de cadastrar MVA deveria estar na trilha")
    js = adm.get("/antecipacao.js").text
    checar('id="ant-l-modalidade"' in js and 'id="ant-mva"' in js
           and "/api/antecipacao/mva" in js and 'id="ant-codigos-receita"' in js,
           "a tela deveria ter a modalidade e a tabela de MVA")


def main() -> int:
    nucleo()
    banco()
    web()
    print("OK - antecipacao total: MVA, modalidade por item, totais, tabela e web")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
