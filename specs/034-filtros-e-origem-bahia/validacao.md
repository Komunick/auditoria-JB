# Validação — Spec 034

Rodado em 10/12/2026, na branch `034-antecipacao-filtros-bahia`.

| Critério | Verificação | Resultado |
|---|---|---|
| CA-01 nota da Bahia guardada | `test_antecipacao_origem_bahia.py`, `test_web_antecipacao.py` e navegador | Situação "Guardada sem antecipação", sem valor a recolher, XML guardado |
| CA-02 sem revisão, aprovação, total ou exportação | `test_antecipacao_origem_bahia.py`, `test_web_antecipacao.py` | Aprovar, decidir item, trocar o cálculo e reabrir devolvem `NOTA_SEM_ANTECIPACAO` (409); Totais e exportação sem a nota |
| CA-03 origem na lista | os mesmos testes e navegador | "Todas (4)", "De fora da Bahia (3)", "Da Bahia (1)"; cada botão lista só as suas |
| CA-04 UF, fornecedor e pendentes | os mesmos testes e navegador | UF GO: 1 nota; fornecedor "minas": 1 nota; só com item aguardando: 1 nota; filtro inválido: 422 |
| CA-05 resultado da importação | `test_antecipacao_filtros_ui.py` e navegador | Lote de 4 XML: "Todas (4)", "De fora da Bahia (2)", "Da Bahia (2)" |
| CA-06 área de filtros e Limpar | `test_antecipacao_filtros_ui.py` e navegador | "(2 em uso)" com dois filtros; o Limpar volta para as 4 notas |
| CA-07 nota da Bahia aberta | `test_antecipacao_filtros_ui.py` e navegador | Sem aprovar, lote ou regime; com aviso, itens, DANFE e exclusão |

- Regressão: os dois testes novos dependem da situação e dos filtros novos e
  falham no código anterior.
- Testes que mudaram por causa da regra: `test_antecipacao_ba.py`,
  `test_antecipacao_store.py` e `test_web_antecipacao.py` esperavam a recusa
  da nota da Bahia; `test_tour_ui.py` contava 9 passos e o tour tem 10.
- Navegador: servidor local com notas sintéticas, sem erro no console.
- Suíte: 124 OK, 2 pulados, 0 falhas.

Não testado: produção. Notas da Bahia recusadas antes desta entrega não
foram guardadas; para aparecerem, o XML precisa ser enviado de novo.
