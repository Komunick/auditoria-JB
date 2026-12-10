# Spec 034 — Filtros da aba 11 e notas de fornecedor da Bahia (10/12/2026)

Pedido da direção da Komunick em 10/12/2026, depois do uso da aba 11 em
produção. Trilha A do Komunick Patterns (ajuste em funcionalidade existente).

## O que foi pedido

1. A tela de antecipação está confusa.
2. Uma área de filtros.
3. Filtrar o que é e o que não é da Bahia.

Escopo combinado no mesmo dia: filtro de origem na lista e no resultado da
importação, com as notas da Bahia guardadas; filtros numa área própria; menos
texto na tela. A nota aberta não foi reorganizada nesta entrega.

## Como era

- A nota de fornecedor da Bahia era recusada na importação ("Origem BA: fora
  do escopo interestadual") e não ficava em lugar nenhum. A lista só tinha
  compras de fora do estado, então não havia o que separar.
- Os filtros da lista (busca, empresa, competência e situação) ficavam soltos
  acima da tabela.
- O topo da aba, a importação e as chaves tinham parágrafos longos, que
  repetem o que o tour "Como usar esta ferramenta" já explica.

## O que mudou

- **Nota de fornecedor da Bahia:** passa a ser guardada com a situação "Sem
  antecipação (Bahia)". Não tem conta, revisão nem aprovação: os itens ficam
  fora do cálculo, com o motivo. Ela não entra nos Totais nem na planilha
  exportada. Dá para abrir (dados, itens e DANFE) e para excluir, com motivo.
- **Área de filtros na lista:** origem (Todas, De fora da Bahia, Da Bahia,
  cada uma com a quantidade), busca, empresa, fornecedor (nome ou CNPJ), UF de
  origem, competência, situação e "Só com item aguardando decisão". A área
  mostra quantos filtros estão em uso e o "Limpar filtros" zera todos.
- **Resultado da importação e das chaves:** ganhou a coluna UF e o mesmo
  filtro de origem, quando há nota da Bahia no lote. Filtrar não consulta o
  servidor.
- **Chaves:** a chave de fornecedor da Bahia aparece como "Falta o XML", com o
  aviso de que não há antecipação. A busca na SEFAZ continua sem consultar
  essas chaves, para não gastar o limite por hora.
- **Menos texto:** o topo da aba, a importação, as chaves, a busca na SEFAZ e
  os avisos da redução na nota ficaram mais curtos. O detalhe continua no
  tour, que ganhou um passo sobre os filtros.

## O que não mudou

- A conta da antecipação parcial, do DIFAL e da antecipação total.
- As outras recusas da importação: destino fora da Bahia, nota cancelada ou
  denegada, modelo diferente de 55, importação direta.
- A calculadora continua recusando origem BA.
- Notas já importadas e os totais já aprovados.

## Decisão registrada

Guardar a nota da Bahia muda a regra das specs 027 a 033, que a recusavam. A
escolha foi da direção da Komunick em 10/12/2026 ("nos dois lugares"). A regra
fiscal é a mesma: compra dentro do estado não tem antecipação nem DIFAL nesta
ferramenta.

## Pendência

- **P-01** O que mais está confuso na tela, na visão da equipe fiscal? A nota
  aberta não foi reorganizada.

## Critérios de aceite

- **CA-01** XML de fornecedor da Bahia é guardado sem conta e aparece no
  resultado da importação como "Guardada sem antecipação".
- **CA-02** A nota da Bahia não pode ser revisada, aprovada nem reaberta, e
  não entra nos Totais nem na exportação.
- **CA-03** A lista filtra por origem e mostra a quantidade de cada uma.
- **CA-04** A lista filtra por UF, fornecedor e item aguardando decisão;
  filtro inválido devolve erro.
- **CA-05** O resultado da importação separa Bahia e fora da Bahia.
- **CA-06** Os filtros ficam numa área própria e o "Limpar filtros" zera todos.
- **CA-07** A nota da Bahia abre numa tela sem aprovação, lote ou regime.
