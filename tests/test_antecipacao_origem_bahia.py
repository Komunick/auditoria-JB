"""Nota de fornecedor da Bahia e filtros da lista (spec 034).

Pedido de 10/12/2026: a tela precisa separar o que e' e o que nao e' da Bahia.
Antes a nota de fornecedor da Bahia era recusada na importacao; agora ela e'
guardada sem conta, so para consulta, e a lista filtra por origem.

Aqui, a parte do banco: a nota da Bahia nunca entra em conta, aprovacao,
total ou exportacao, e os filtros novos (origem, UF, fornecedor e item
aguardando decisao) devolvem o que prometem.
"""

from __future__ import annotations

import os
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from auditoria_fiscal.core import antecipacao_ba as ab  # noqa: E402
from auditoria_fiscal.core.antecipacao_nfe import ler_nfe  # noqa: E402
from auditoria_fiscal.ferramentas.antecipacao_store import (  # noqa: E402
    ESTADO_SEM_ANTECIPACAO, ESTADOS, AntecipacaoStore)

import nfe_sintetica as fab  # noqa: E402

QUEM = {"usuario_id": 7, "usuario_login": "ana"}


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def importar(store, xml: bytes, *, finalidade="revenda", sha="c") -> dict:
    return store.importar(
        ler_nfe(xml), sha256=sha * 64,
        parametros=ab.validar_parametros("antecipacao_parcial", False,
                                         store.configuracao()["componentes"]),
        finalidade=finalidade, **QUEM)


def erro_de(funcao) -> str:
    try:
        funcao()
    except ab.ErroAntecipacao as exc:
        return exc.codigo
    return ""


def main() -> int:
    pasta = tempfile.mkdtemp(prefix="antecipacao_bahia_")
    store = AntecipacaoStore(os.path.join(pasta, "antecipacao.db"))
    um = [fab.item(p_icms="7.00", v_icms="70.00")]

    sp = importar(store, fab.xml_nfe(um, uf="SP", numero=1,
                                     nome_emit="ATACADO PAULISTA SA"), sha="1")
    go = importar(store, fab.xml_nfe([fab.item(p_icms="12.00", v_icms="120.00")],
                                     uf="GO", numero=2, nome_emit="GOIAS DISTRIBUIDORA"),
                  finalidade="", sha="2")
    ba = importar(store, fab.xml_nfe([fab.item(p_icms="18.00", v_icms="180.00")],
                                     uf="BA", numero=3, nome_emit="FORNECEDOR BAIANO LTDA"),
                  sha="3")

    # A nota da Bahia entra, mas sem conta.
    checar(sp["situacao"] == "importada" and go["situacao"] == "importada", (sp, go))
    checar(ba["situacao"] == "sem_antecipacao" and ba["mensagem"] == ab.MOTIVO_ORIGEM_BA
           and "a_recolher" not in ba, ba)
    checar(store.contar("nota") == 3, "a nota da Bahia e' guardada")
    d = store.detalhar(ba["nota_id"])
    checar(d["estado"] == ESTADO_SEM_ANTECIPACAO and d["a_recolher"] == 0
           and d["pendentes"] == 0, (d["estado"], d["a_recolher"], d["pendentes"]))
    checar(all(i["decisao"] == ab.DECISAO_EXCLUIR and i["a_recolher"] is None
               and i["decisao_motivo"] == ab.MOTIVO_ORIGEM_BA for i in d["itens"]),
           "item da nota da Bahia fica fora do calculo, com o motivo")
    checar(d["reducao_simulada"] is None, "nota da Bahia nao tem reducao")
    checar(ESTADO_SEM_ANTECIPACAO in ESTADOS, "a situacao tem rotulo")

    # Nao se revisa nem se aprova o que nao tem conta.
    rev = d["revision"]
    checar(erro_de(lambda: store.aprovar(ba["nota_id"], revision=rev, **QUEM))
           == "NOTA_SEM_ANTECIPACAO", "aprovar a nota da Bahia")
    checar(erro_de(lambda: store.alterar_itens(
        ba["nota_id"], [d["itens"][0]["id"]], revision=rev,
        decisao=ab.DECISAO_CALCULAR, motivo="tentativa", **QUEM))
        == "NOTA_SEM_ANTECIPACAO", "decidir item da nota da Bahia")
    checar(erro_de(lambda: store.alterar_nota(
        ba["nota_id"], {"metodo": "por_dentro"}, revision=rev, **QUEM))
        == "NOTA_SEM_ANTECIPACAO", "trocar o calculo da nota da Bahia")
    checar(erro_de(lambda: store.reabrir(ba["nota_id"], "tentativa", revision=rev,
                                         **QUEM)) == "NOTA_SEM_ANTECIPACAO",
           "reabrir a nota da Bahia")
    checar(store.detalhar(ba["nota_id"])["estado"] == ESTADO_SEM_ANTECIPACAO,
           "a nota da Bahia nao muda de situacao")

    # Mudar o regime da empresa recalcula as notas em revisao, nao a da Bahia.
    store.definir_regime(fab.CNPJ_DEST, ab.REGIME_SIMPLES, credenciada=True, **QUEM)
    d = store.detalhar(ba["nota_id"])
    checar(d["estado"] == ESTADO_SEM_ANTECIPACAO and d["a_recolher"] == 0
           and d["itens"][0]["decisao"] == ab.DECISAO_EXCLUIR,
           "regime novo nao mexe na nota da Bahia")

    # Filtros da lista.
    def numeros(**filtros):
        r = store.listar_notas(**filtros)
        return sorted(n["numero"] for n in r["itens"]), r

    nums, r = numeros()
    checar(nums == ["1", "2", "3"] and r["origens"] == {"todas": 3, "ba": 1, "fora": 2},
           (nums, r["origens"]))
    nums, r = numeros(origem="fora")
    checar(nums == ["1", "2"] and r["total"] == 2
           and r["origens"] == {"todas": 3, "ba": 1, "fora": 2}, (nums, r["origens"]))
    checar(numeros(origem="ba")[0] == ["3"], "so a da Bahia")
    checar(numeros(uf="GO")[0] == ["2"] and numeros(uf="go")[0] == ["2"], "UF de origem")
    checar(numeros(uf="BA", origem="fora")[0] == [], "UF BA e origem de fora nao combinam")
    checar(numeros(fornecedor="paulista")[0] == ["1"], "fornecedor pelo nome")
    checar(numeros(fornecedor=fab.CNPJ_EMIT[:8])[0] == ["1", "2", "3"],
           "fornecedor pelo CNPJ")
    checar(numeros(fornecedor="99.888.777/0001-66")[0] == ["1", "2", "3"],
           "fornecedor pelo CNPJ com pontuacao")
    # A nota de GO entrou sem finalidade: o item dela aguarda decisao.
    checar(numeros(pendentes=True)[0] == ["2"], "so com item aguardando decisao")
    checar(numeros(estado=ESTADO_SEM_ANTECIPACAO)[0] == ["3"], "situacao sem antecipacao")
    # A contagem por origem respeita os outros filtros.
    checar(numeros(fornecedor="baiano")[1]["origens"] == {"todas": 1, "ba": 1, "fora": 0},
           "contagem por origem com outro filtro")
    for ruim in ({"origem": "x"}, {"uf": "ZZ"}):
        try:
            store.listar_notas(**ruim)
            checar(False, f"filtro invalido deveria ser recusado: {ruim}")
        except ValueError:
            pass

    # Totais e exportacao: a nota da Bahia nao aparece, nem como "em revisao".
    resumo = store.resumo()
    checar(sum(l["notas"] for l in resumo) == 2, [l["notas"] for l in resumo])
    chaves = {i["chave"] for i in store.itens_para_exportar()}
    checar(len(chaves) == 2 and d["chave"] not in chaves,
           "a exportacao nao leva a nota da Bahia")

    # Importar de novo nao duplica; excluir tira da lista e deixa o evento.
    de_novo = importar(store, fab.xml_nfe([fab.item(p_icms="18.00", v_icms="180.00")],
                                          uf="BA", numero=3), sha="4")
    checar(de_novo["situacao"] == "duplicada"
           and de_novo["estado"] == ESTADO_SEM_ANTECIPACAO, de_novo)
    saida = store.excluir_nota(ba["nota_id"], "importada por engano",
                               revision=d["revision"], **QUEM)
    checar(saida["sha256"] == "3" * 64 and store.contar("nota") == 2, saida)
    checar(any(e["tipo"] == "nota_excluida" for e in store.eventos_gerais()),
           "a exclusao fica na trilha")

    store.fechar()
    print("OK - antecipacao: nota da Bahia sem conta e filtros da lista")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
