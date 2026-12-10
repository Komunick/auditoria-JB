"""Reducao simulada de 20% na propria nota e nota com item sem decisao (spec 033).

Dois relatos de uso em producao (10/12/2026):

- a pergunta do "Aprovar nota" mostrava R$ 0,00: os itens estavam sem
  finalidade, aguardando decisao, e item assim nao entra na soma;
- a reducao de 20% do Simples so aparecia nos Totais, e so depois de aprovar.

Aqui, a parte do banco: a nota leva a propria reducao (antes e depois de
aprovada) e o motivo quando nao ha; a regra e' a mesma dos Totais.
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
    SEM_REDUCAO_CREDENCIAMENTO, SEM_REDUCAO_FORA_DO_SIMPLES,
    SEM_REDUCAO_PARCIAL, SEM_REDUCAO_REGIME, AntecipacaoStore,
    simular_reducao)

import nfe_sintetica as fab  # noqa: E402

QUEM = {"usuario_id": 7, "usuario_login": "ana"}


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def importar(store, xml: bytes, *, metodo, finalidade) -> dict:
    return store.importar(
        ler_nfe(xml), sha256="b" * 64,
        parametros=ab.validar_parametros(metodo, False,
                                         store.configuracao()["componentes"]),
        finalidade=finalidade, **QUEM)


def da_lista(store, nota_id: int) -> dict:
    return next(n for n in store.listar_notas()["itens"] if n["id"] == nota_id)


def main() -> int:
    pasta = tempfile.mkdtemp(prefix="antecipacao_reducao_")
    store = AntecipacaoStore(os.path.join(pasta, "antecipacao.db"))

    # A regra, sozinha: Simples + credenciada + antecipacao parcial.
    vinte = ab.para_decimal("20")
    checar(simular_reducao("", True, 13500, vinte) == (None, SEM_REDUCAO_REGIME), "sem regime")
    checar(simular_reducao("outro", True, 13500, vinte)
           == (None, SEM_REDUCAO_FORA_DO_SIMPLES), "fora do Simples")
    checar(simular_reducao(ab.REGIME_SIMPLES, False, 13500, vinte)
           == (None, SEM_REDUCAO_CREDENCIAMENTO), "sem credenciamento")
    checar(simular_reducao(ab.REGIME_SIMPLES, True, 0, vinte)
           == (None, SEM_REDUCAO_PARCIAL), "sem antecipacao parcial")
    checar(simular_reducao(ab.REGIME_SIMPLES, True, 13500, vinte) == (2700, ""),
           "20% de 135,00 = 27,00")

    # ------------------------------------------------------------------
    # O relato do R$ 0,00: nota importada sem finalidade. O item tem conta
    # (1.000 x 13,5% = 135,00), mas aguarda decisao e NAO entra na soma.

    r = importar(store, fab.nota_sp_com_destaque(1), metodo=ab.METODO_PARCIAL,
                 finalidade="")
    nota_id = r["nota_id"]
    d = store.detalhar(nota_id)
    checar(d["pendentes"] == 1 and d["a_recolher"] == 0, (d["pendentes"], d["a_recolher"]))
    checar(d["itens"][0]["a_recolher"] == 13500 and d["itens"][0]["decisao"] == "",
           d["itens"][0])
    checar(d["parcial"] == 0 and d["reducao_simulada"] is None,
           "item sem decisao nao entra na base da reducao")
    try:
        store.aprovar(nota_id, revision=d["revision"], **QUEM)
        checar(False, "nota com item sem decisao nao pode ser aprovada")
    except ab.ErroAntecipacao as exc:
        checar(exc.codigo in ("ITENS_SEM_DECISAO", "REGIME_NAO_INFORMADO"), exc.codigo)

    # Definida a finalidade, o item entra na soma.
    d = store.alterar_itens(nota_id, [d["itens"][0]["id"]], finalidade="revenda",
                            revision=d["revision"], **QUEM)
    checar(d["pendentes"] == 0 and d["a_recolher"] == 13500 and d["parcial"] == 13500, d["a_recolher"])

    # ------------------------------------------------------------------
    # A reducao na nota, ainda em revisao

    checar(d["reducao_simulada"] is None and d["reducao_motivo"] == SEM_REDUCAO_REGIME, d["reducao_motivo"])
    store.definir_regime(fab.CNPJ_DEST, ab.REGIME_SIMPLES, **QUEM)
    d = store.detalhar(nota_id)
    checar(d["reducao_simulada"] is None and d["a_recolher_com_reducao"] is None
           and d["reducao_motivo"] == SEM_REDUCAO_CREDENCIAMENTO,
           "P-04: sem o credenciamento nao ha reducao, e a nota diz por que")
    store.definir_regime(fab.CNPJ_DEST, ab.REGIME_SIMPLES, credenciada=True, **QUEM)
    d = store.detalhar(nota_id)
    checar(d["estado"] == "em_revisao", d["estado"])
    checar(d["reducao_simulada"] == 2700 and d["a_recolher_com_reducao"] == 10800
           and d["reducao_motivo"] == "" and d["reducao_percentual"] == "20",
           (d["reducao_simulada"], d["a_recolher_com_reducao"], d["reducao_motivo"]))
    checar(d["vencimento_referencia"] == "2026-11-25", d["vencimento_referencia"])
    linha = da_lista(store, nota_id)
    checar(linha["reducao_simulada"] == 2700 and linha["a_recolher_com_reducao"] == 10800
           and linha["vencimento_referencia"] == "2026-11-25",
           "a lista de notas leva a mesma reducao")

    # Aprovada: a nota e os Totais dizem o mesmo.
    d = store.aprovar(nota_id, revision=d["revision"], **QUEM)
    checar(d["reducao_simulada"] == 2700 and d["a_recolher_com_reducao"] == 10800, d)
    total = store.resumo(competencia="10/2026")[0]
    checar(total["reducao_simulada"] == d["reducao_simulada"]
           and total["aprovado_com_reducao"] == d["a_recolher_com_reducao"]
           and total["reducao_motivo"] == "", total)

    # ------------------------------------------------------------------
    # DIFAL nao tem a reducao (spec 032), mesmo na empresa credenciada.

    r2 = importar(store, fab.nota_sp_com_destaque(2),
                  metodo=ab.METODO_DIFERENCA_ALIQUOTAS, finalidade="uso_consumo")
    d2 = store.detalhar(r2["nota_id"])
    checar(d2["a_recolher"] > 0 and d2["parcial"] == 0
           and d2["reducao_simulada"] is None
           and d2["reducao_motivo"] == SEM_REDUCAO_PARCIAL, d2["reducao_motivo"])
    # Um item passado para antecipacao parcial ganha a reducao so sobre ele.
    d2 = store.alterar_itens(r2["nota_id"], [d2["itens"][0]["id"]],
                             modalidade=ab.MODALIDADE_PARCIAL, finalidade="revenda",
                             revision=d2["revision"], **QUEM)
    checar(d2["parcial"] == 13500 and d2["reducao_simulada"] == 2700, d2["parcial"])

    # Fora do Simples nao ha simulacao.
    store.definir_regime(fab.CNPJ_DEST, "outro", **QUEM)
    d = store.detalhar(nota_id)
    checar(d["reducao_simulada"] is None
           and d["reducao_motivo"] == SEM_REDUCAO_FORA_DO_SIMPLES, d["reducao_motivo"])

    store.fechar()
    print("OK - antecipacao: reducao simulada na nota e nota com item sem decisao")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
