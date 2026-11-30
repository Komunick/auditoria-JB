# Plano — Spec 030 (Antecipação total, ST com MVA)

## Arquitetura

Nenhum módulo novo: a antecipação total entra nas mesmas camadas da spec 027.
Sem dependência nova, sem processo novo e sem variável de ambiente nova.

| Camada | Arquivo | O que muda |
|---|---|---|
| Núcleo | `core/antecipacao_ba.py` | `calcular_total`, `mva_ajustada`, `TabelaMva`, `validar_mva`, `mva_do_item`; `avaliar_item` recebe a modalidade, a tabela de MVA, a MVA do item e o ajuste |
| Persistência | `ferramentas/antecipacao_store.py` | schema 4: tabela `mva` e três colunas em `item`; `alterar_itens` com a modalidade; totais separados |
| Saída | `ferramentas/relatorio_antecipacao.py` | colunas de modalidade e MVA; totais por modalidade; aviso nos metadados |
| Web | `web/rotas_antecipacao.py` | `GET/POST /mva`, `POST /mva/{id}/encerrar`; modalidade no `PUT /notas/{id}/itens`; catálogo e resumo |
| Tela | `webui/antecipacao.js` | modalidade na ação em lote dos itens; tabela de MVA; coluna da antecipação total nos totais |

`avaliar_item` continua sendo a única porta do cálculo de um item. Sem os
argumentos novos, ele devolve exatamente o que devolvia: os testes da spec 027
passam sem alteração.

## Conta

```
MVA ajustada = (1 + MVA original) × (1 − ALQ interestadual) ÷ (1 − ALQ interna) − 1
base         = valor da operação × (1 + MVA aplicada)
ICMS interno = base × ALQ interna
a recolher   = ICMS interno − crédito
```

A MVA ajustada entra na base com todas as casas. Os valores mostrados
(`mva_ajustada`, `mva_aplicada`, base, ICMS interno, a recolher) têm duas.
É assim que o exemplo do Fiscal fecha em 1.627,17.

## Modelo de dados (`antecipacao.db`, schema 4)

- `mva` — NCM (prefixo) e/ou CEST, descrição, percentual (MVA original),
  vigência, base legal, quem criou e quem encerrou. Triggers: percentual e
  alcance imutáveis; sem exclusão. Nasce vazia.
- `item.modalidade` (`''` = parcial ou DIFAL; `'total'`), `item.mva_informada`
  (texto do percentual ou NULL) e `item.mva_ajustar` (0/1, padrão 1).

Migração: `CREATE TABLE IF NOT EXISTS` e `ALTER TABLE item ADD COLUMN` quando
a coluna falta. A memória dos itens antigos não é refeita na migração: ela
ganha os campos novos quando a nota é recalculada. Nota aprovada não é
tocada.

## Memória do item em antecipação total

`modalidade`, `metodo` (`antecipacao_total`), `mva_original`, `mva_ajustada`,
`mva_aplicada`, `mva_ajuste`, `mva_origem` (`tabela` ou `informada`),
`mva_base_legal`, `base_calculo`, `icms_interno`, `a_recolher` e
`comparativos` com o valor pela outra opção de MVA.

## Permissões

Nenhuma nova. Mudar a modalidade e a MVA do item é `antecipacao.revisar`;
manter a tabela de MVA é `antecipacao.configurar`.

## Testes

`tests/test_antecipacao_total.py`, em três partes: núcleo (o exemplo do
Fiscal, a outra opção de MVA, a tabela e as pendências), banco (modalidade,
totais, imutabilidade da tabela, nota aprovada e migração) e web (permissões,
o exemplo pela API, planilha e trilha). Os testes da spec 027 ficam como
estão e fazem a regressão.

## Deploy (do dono)

1. Nenhum pacote novo e nenhuma variável nova.
2. O banco migra sozinho na primeira abertura.
3. A tabela de MVA começa vazia: enquanto ninguém cadastrar, o item em
   antecipação total fica sem cálculo, a menos que a MVA seja informada no
   próprio item.
