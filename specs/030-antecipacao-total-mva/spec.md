# Spec 030 — Antecipação total (ST com MVA) na aba 11

Pedido da direção da Komunick em 30/11/2026: concluir o que os dois documentos
da JB Fraga pedem e ainda falta na aba 11. A Fonte B pede "classificação
tributária: identificar antecipação parcial, antecipação tributária com
encerramento de tributação, substituição tributária" e avisa que "a
antecipação total não pode utilizar automaticamente essa mesma fórmula: ela
pode exigir margem de valor agregado". A equipe fiscal respondeu em
27/11/2026 (P-09 da spec 027) que é a próxima etapa e mandou um exemplo.

Trilha B do Komunick Patterns. Branch empilhada na
`029-antecipacao-consulta-chave`.

## O problema

Hoje o item com indício de ST só vai para decisão manual e, na prática, fica
fora do cálculo. O Fiscal faz a conta da antecipação total à mão.

## O exemplo do Fiscal (resposta à P-09)

Valores fictícios: produtos R$ 1.000,00, frete FOB R$ 50,00, IPI R$ 0,00, MVA
original 40%, alíquota interestadual 12%, alíquota interna 20,5%.

| Passo | Conta | Resultado |
|---|---|---|
| MVA ajustada (art. 289, §14, do RICMS/BA) | (1 + 0,40) × (1 − 0,12) ÷ (1 − 0,205) − 1 | 54,97% |
| Base de cálculo | (1.000,00 + 50,00) × (1 + 54,97%) | 1.627,17 |
| ICMS interno | 1.627,17 × 20,5% | 333,57 |
| Crédito (ICMS destacado a 12%) | 1.050,00 × 12% | 126,00 |
| A recolher | 333,57 − 126,00 | **207,57** |

Do mesmo texto: "a MVA de 40% é apenas ilustrativa. Na operação real, deve ser
consultada a MVA correspondente à mercadoria, conforme NCM, descrição e
enquadramento na legislação baiana" e "nas hipóteses em que se aplica a MVA
ajustada, utiliza-se a fórmula do art. 289, §14".

A base de 1.627,17 só sai com a MVA ajustada **sem arredondar** (54,9685…%);
com 54,97% arredondado daria 1.627,19. O sistema preserva a precisão
intermediária, como na spec 027.

## Escopo desta entrega

1. **Modalidade por item:** "antecipação parcial ou DIFAL" (o que já existia)
   ou "antecipação total (ST com MVA)". Quem escolhe é uma pessoa, item a
   item ou em grupo. O sistema não classifica sozinho.
2. **Cálculo da antecipação total** pela conta do exemplo, com memória por
   item: MVA original, MVA ajustada, MVA aplicada, base, ICMS interno, crédito
   e valor a recolher.
3. **Tabela de MVA** editável por vigência, com alcance por CEST ou por
   prefixo de NCM e base legal. **Nasce vazia**: nenhuma MVA é inventada pelo
   desenvolvimento.
4. **MVA informada no item**, para quando o produto não está na tabela.
5. **MVA ajustada ou não:** parâmetro do item. O padrão é ajustar pela fórmula
   do art. 289, §14; quem revisa pode usar a MVA como informada (por exemplo,
   quando ela já veio ajustada). A memória mostra o valor pela outra opção.
6. **Sem MVA, sem cálculo:** o item fica impedido, sem valor.
7. **ST já retida pelo fornecedor** (ST destacada na nota ou CST/CSOSN de ST):
   o item continua pedindo decisão humana, com motivo.
8. **Aviso de enquadramento:** item que está como parcial e cujo produto
   aparece na tabela de MVA recebe um aviso para conferir a modalidade.
9. **Totais separados** por empresa e competência: antecipação parcial e
   DIFAL de um lado, antecipação total do outro, com o código de receita do
   DAE de cada um como referência.
10. **Redução de 20%:** não alcança a antecipação total (Fonte B: "não deve
    ser aplicada indistintamente à antecipação total").
11. **Exportação em Excel** com a modalidade e as MVA.

## Fora do escopo

- Carga da tabela de MVA a partir do Anexo 1 do RICMS/BA. A tabela é mantida
  pela equipe fiscal (ver P-02).
- Classificação automática do item como ST.
- Pauta fiscal, preço máximo ao consumidor, base de cálculo reduzida na ST,
  FCP da ST e encerramento de tributação.
- Emissão de DAE ou guia.

## Regras implementadas

### Conta

- Valor da operação e crédito: os mesmos da spec 027 (parcelas por parâmetro;
  ICMS destacado ou crédito presumido arredondado a centavos).
- Alíquota interestadual do ajuste: a destacada na nota ou, sem destaque, a de
  referência usada no crédito presumido.
- MVA ajustada = (1 + MVA original) × (1 − alíquota interestadual) ÷
  (1 − alíquota interna) − 1.
- Base = valor da operação × (1 + MVA aplicada). ICMS interno = base ×
  alíquota interna. A recolher = ICMS interno − crédito.
- Arredondamento a duas casas só nos valores mostrados e no resultado.

### De onde vem a MVA

1. A informada no item, se houver.
2. Senão, a linha vigente da tabela na data da nota: primeiro por CEST igual,
   depois pelo prefixo de NCM mais longo; entre iguais, a vigência mais
   recente.
3. Senão, o item fica impedido.

### Pendências novas

| Tipo | Caso |
|---|---|
| Impede | antecipação total sem MVA; MVA ajustada sem alíquota interestadual |
| Decisão | antecipação total em item com ST já indicada na nota |
| Aviso | item parcial com produto na tabela de MVA; MVA informada no item |

O método da nota (spec 027) não se aplica ao item em antecipação total, e o
aviso de método por regime não aparece nele.

### Códigos de receita (referência)

Página "Código da Receita" da SEFAZ-BA, consultada em 30/11/2026: **2175**
"ICMS Antecipação Parcial" e **1145** "ICMS Antecip. Tribut. Anexo 01 – RICMS".
O sistema só mostra os códigos; não emite DAE. O código do DIFAL de uso e
consumo não foi confirmado e não é mostrado.

## Decisões de projeto

- **D-01** A modalidade é do item, não da nota: a mesma nota pode trazer
  produto com e sem ST.
- **D-02** A tabela de MVA nasce vazia. Linha de MVA não muda de valor: nova
  vigência encerra a anterior, como na tabela de alíquotas.
- **D-03** O padrão é ajustar a MVA, porque é a única conta exemplificada pelo
  Fiscal. A outra opção fica na memória como comparativo.
- **D-04** Os totais passam a separar as duas modalidades; a soma geral
  continua existindo.
- **D-05** Nota aprovada guarda a MVA usada na memória e não muda com a
  tabela.

## Pendências para a equipe fiscal da JB

- **P-01 Quando a MVA não é ajustada.** O texto diz "nas hipóteses em que se
  aplica a MVA ajustada". Quais são as hipóteses em que não se aplica (por
  exemplo, fornecedor do Simples Nacional)? Hoje a pessoa escolhe item a item.
- **P-02 Tabela de MVA.** Quem carrega as MVA do Anexo 1 e com que vigência?
  O Anexo 1 já traz MVA por alíquota de origem: cadastra-se a original (e o
  sistema ajusta) ou a já ajustada (sem ajustar)?
- **P-03 Redução de 20%.** Confirma que não vale para a antecipação total?
- **P-04 ST retida pelo fornecedor.** Quando a nota já traz a ST, há algum
  complemento a recolher, ou o item sempre fica fora?
- **P-05 Finalidade.** A antecipação total vale só para mercadoria de
  revenda? Hoje o sistema não restringe.
- **P-06 Código de receita do DIFAL** de uso e consumo.

## Critérios de aceite

- CA-01 O exemplo do Fiscal reproduz todas as linhas: 54,97%, 1.627,17,
  333,57, 126,00 e 207,57.
- CA-02 Sem ajustar, a mesma nota usa 40%: base 1.470,00, ICMS 301,35, a
  recolher 175,35; a memória mostra o valor pela outra opção.
- CA-03 Antecipação total sem MVA fica sem valor (não zero) e sem decisão.
- CA-04 A MVA informada no item vence a da tabela; a da tabela segue CEST,
  depois NCM mais longo, depois vigência.
- CA-05 Item com ST já indicada na nota pede decisão mesmo em antecipação
  total.
- CA-06 Mudar a tabela de MVA não altera nota aprovada.
- CA-07 Linha de MVA não aceita mudança de valor nem exclusão; nova vigência
  encerra a anterior.
- CA-08 Os totais separam as modalidades, e a redução simulada não inclui a
  antecipação total.
- CA-09 Quem só revisa muda a modalidade do item, mas não a tabela de MVA.
- CA-10 Os resultados da spec 027 não mudam para item em antecipação parcial.
- CA-11 Banco dos schemas anteriores abre e migra sem perda.
