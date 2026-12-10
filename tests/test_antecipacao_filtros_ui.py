"""Tela da aba 11: area de filtros e origem do fornecedor (spec 034).

Checagem estatica do `antecipacao.js`: os filtros existem, vao na consulta da
lista, o resultado da importacao separa Bahia e fora da Bahia e a nota da
Bahia abre numa tela sem conta nem aprovacao.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def main() -> int:
    raiz = Path(__file__).resolve().parents[1]
    js = (raiz / "webui" / "antecipacao.js").read_text(encoding="utf-8")
    css = (raiz / "webui" / "estilo.css").read_text(encoding="utf-8")

    # Os filtros ficam juntos, numa area propria.
    inicio = js.index('<fieldset class="ant-filtros" id="ant-filtros">')
    area = js[inicio:js.index("</fieldset>", inicio)]
    for campo in ("ant-f-origem", "ant-f-texto", "ant-f-empresa", "ant-f-fornecedor",
                  "ant-f-uf", "ant-f-competencia", "ant-f-estado", "ant-f-pendentes",
                  "ant-f-limpar"):
        checar(f'id="{campo}"' in area, f"o filtro {campo} deveria estar na area de filtros")
    checar(re.findall(r'data-origem="([a-z]*)"', area) == ["", "fora", "ba"],
           "origem: todas, de fora da Bahia e da Bahia")
    checar("De fora da Bahia" in area and "Da Bahia" in area, "rotulos da origem")

    # Cada filtro vai na consulta da lista e o Limpar zera todos.
    consulta = js[js.index("function filtrosNotas()"):js.index("let origemLista")]
    for parametro in ("texto", "cnpj", "competencia", "estado", "origem", "uf",
                      "fornecedor", "pendentes"):
        checar(f'p.set("{parametro}"' in consulta, f"a lista deveria filtrar por {parametro}")
    inicio = js.index('$("ant-f-limpar").addEventListener')
    limpar = js[inicio:js.index("carregarNotas();", inicio)]
    checar('"ant-f-fornecedor"' in limpar and '"ant-f-uf"' in limpar
           and '$("ant-f-pendentes").checked = false' in limpar
           and 'origemLista = ""' in limpar, "o Limpar zera os filtros novos")
    checar("dados.origens" in js, "os botoes de origem mostram a contagem")

    # Resultado da importacao e das chaves: filtro por origem, sem nova consulta.
    checar('id="ant-i-origem"' in js and 'id="ant-chaves-origem"' in js,
           "filtro de origem nos resultados da importacao")
    checar('filtroOrigemDoResultado("ant-i-origem", "ant-i-resultado")' in js
           and 'filtroOrigemDoResultado("ant-chaves-origem", "ant-chaves-resultado")' in js,
           "os dois resultados usam o mesmo filtro")
    filtro = js[js.index("function filtroOrigemDoResultado"):js.index("async function carregarNotas")]
    checar("api(" not in filtro, "filtrar o resultado nao consulta o servidor")
    checar(js.count('<tr data-origem="${origemDaUf(l.uf)}">') == 2,
           "cada linha do resultado leva a origem")
    checar('sem_antecipacao: "Guardada sem antecipação"' in js, "rotulo da nota da Bahia")

    # Nota da Bahia: tela propria, sem aprovar, sem lote e sem regime.
    inicio = js.index("function desenharNotaSemAntecipacao")
    tela = js[inicio:js.index("function desenharNota(nota)")]
    checar("if (nota.sem_antecipacao) { desenharNotaSemAntecipacao(nota); return; }" in js,
           "a nota da Bahia abre na tela sem conta")
    for ausente in ("ant-n-aprovar", "ant-lote", "ant-n-regime", "ant-n-reabrir"):
        checar(ausente not in tela, f"a nota da Bahia nao deveria ter {ausente}")
    checar('id="ant-n-sem-antecipacao"' in tela and 'id="ant-n-excluir"' in tela
           and 'id="ant-n-danfe"' in tela, "aviso, DANFE e exclusao na nota da Bahia")

    # Estilo da area de filtros.
    for seletor in (".ant-filtros {", ".ant-origem button.ativa {", ".ant-neutro {"):
        checar(seletor in css, f"faltou o estilo {seletor}")

    print("OK - filtros UI: area de filtros, origem Bahia e nota sem antecipacao")
    return 0


if __name__ == "__main__":
    sys.exit(main())
