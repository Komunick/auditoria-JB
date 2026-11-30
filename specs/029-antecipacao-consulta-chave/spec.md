# Spec 029 — Busca da NF-e na SEFAZ pela chave de acesso (aba 11)

Pedido da direção da Komunick em 30/11/2026: concluir o que os dois documentos
da JB Fraga pedem e ainda falta na aba 11. Esta spec trata da primeira frase do
pedido original (Fonte B): "a ideia é que o sistema leia a chave da nota
fiscal, abra o DANFE" e "coloque a opção de incluir várias chaves ao mesmo
tempo". A equipe fiscal confirmou o interesse em 27/11/2026 (P-10 da spec 027):
"Todos os clientes têm o certificado ativo. Mas também poderá colocar a opção
de incluir os XML de forma manual."

Trilha B do Komunick Patterns. Branch empilhada na `027-antecipacao-icms-ba`.

## O problema

Hoje a aba 11 só valida as chaves coladas e diz de quais falta o XML. Quem usa
ainda precisa baixar cada XML em outro lugar e enviar. O pedido é colar as
chaves e deixar o sistema trazer as notas.

## Como a SEFAZ entrega a nota (fatos da Nota Técnica 2014.002, v1.15)

O único caminho oficial para o destinatário obter o XML pela chave é o Web
Service **NFeDistribuicaoDFe** do Ambiente Nacional, consulta `consChNFe`,
com o certificado digital do interessado.

- **Certificado.** A conexão exige o certificado do interessado; o CNPJ-base
  do certificado tem de ser o do CNPJ consultado (rejeição 593).
- **Manifestação.** "Caso a consulta seja realizada pelo destinatário, o
  Ambiente Nacional irá verificar a existência de sua manifestação (Ciência da
  Operação, Operação não Realizada ou Confirmação de Operação). Em caso da
  existência da manifestação do destinatário, a NF-e será retornada. Caso
  contrário, será retornado apenas o resumo da NF-e." O resumo traz emitente,
  data, valor e situação, sem os produtos.
- **Prazo.** Só notas recebidas pelo Ambiente Nacional nos últimos 90 dias
  (rejeição 632 depois disso).
- **Limite.** 20 consultas por chave por hora. Passou disso, rejeição 656
  (consumo indevido) e o CNPJ fica bloqueado por 1 hora; consultar de novo
  antes de completar a hora reinicia a contagem.
- **Não entrega:** nota cancelada (653), denegada (654), nota em que o CNPJ
  não é destinatário, transportador nem autorizado (640) e a nota ao próprio
  emitente (641).
- **Endereço de produção** (Portal da NF-e, Relação de Serviços Web):
  `https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx`.

## Escopo desta entrega

1. **Buscar várias chaves de uma vez** (até 20 por pedido, o limite da SEFAZ
   por hora). Cada chave tem o seu resultado.
2. **Certificado A1 enviado no pedido** (`.pfx` e senha). Fica só na memória
   durante a busca: não é gravado em banco, em disco nem em log. É o mesmo
   desenho da transmissão da NFS-e (spec 008).
3. **Antes de gastar consulta**, o sistema descarta sozinho: chave inválida,
   repetida, já importada, de emitente da BA e de modelo diferente de 55.
4. **Nota completa** entra pelo mesmo caminho do XML enviado à mão: mesma
   leitura, mesma recusa de nota fora do escopo, mesma regra de duplicidade,
   mesmo XML guardado (o DANFE continua saindo dele).
5. **Só o resumo** (sem manifestação): a nota **não** é importada. A tela
   mostra emitente, data e valor e explica que falta a manifestação do
   destinatário. O sistema não registra manifestação (ver P-01).
6. **Proteção contra o bloqueio.** O sistema conta as consultas da última hora
   por CNPJ e recusa, sem ir à SEFAZ, o que passaria de 20. Depois de uma
   rejeição 656, não consulta aquele CNPJ por 1 hora.
7. **Parada segura.** Falha de rede, tempo esgotado ou 656 interrompem o
   lote; as chaves restantes ficam como "não consultada" e não gastam cota.
8. **Trilha.** Cada consulta que sai fica gravada (CNPJ, chave, ambiente,
   resposta, quem pediu, quando), sem alteração nem exclusão.
9. **Desligada por padrão.** Sem a variável `AUDITORIA_NFE_DFE_AMBIENTE`, a
   busca não existe na tela e a rota responde que não está configurada. Ligar
   é um ato de quem faz o deploy.
10. **Permissão própria**, `antecipacao.consultar_sefaz`, fora do padrão de
    usuário novo. Quem busca também precisa de `antecipacao.importar`.
11. **O envio manual de XML continua igual** (pedido do Fiscal).

## Fora do escopo

- **Registrar a manifestação do destinatário** (Ciência da Operação, evento
  210210). É um ato fiscal assinado com o certificado do cliente. Ver P-01.
- **Baixar todas as notas do período** (`distNSU`) e guardar o último NSU.
- **Guardar o certificado no sistema.** O cadastro de clientes (spec 012)
  guarda só os dados do certificado, não o arquivo.
- Certificado A3 (cartão ou token) e consulta por CPF.
- Conferência de MDF-e vinculado (resposta à P-04 da spec 027): o serviço de
  distribuição de NF-e não traz esse dado.

## Regras implementadas

### Certificado

Recusado antes de qualquer conexão: arquivo que não abre com a senha, sem
chave privada, vencido ou ainda não válido, de autoridade certificadora, sem
CNPJ. O CNPJ consultado é o do certificado; pode-se informar outro (filial)
desde que tenha o mesmo CNPJ-base.

### Resultado por chave

| Situação | Quando | Efeito |
|---|---|---|
| Importada | veio a nota completa e ela está no escopo | nota em revisão, como no envio de XML |
| Já importada | a chave já existia (antes da consulta ou na gravação) | nada muda |
| Fora do escopo | chave de emitente da BA ou modelo ≠ 55 (sem consulta); ou a nota completa foi recusada pelas regras da spec 027 | nada é gravado |
| Só o resumo | a SEFAZ devolveu o resumo | nada é gravado; a tela mostra o resumo |
| Não localizada | cStat 137 | nada é gravado |
| Recusada pela SEFAZ | cStat 217, 632, 640, 641, 653, 654 e demais rejeições | a tela mostra o código, o texto da SEFAZ e o significado |
| Bloqueada | cStat 656, ou limite local atingido | o lote para; o CNPJ espera 1 hora |
| Sem resposta | rede, TLS ou tempo esgotado | o lote para |
| Não consultada | veio depois de uma parada | não gastou consulta |
| Resposta inválida | a nota devolvida tem outra chave ou não é um XML de NF-e | nada é gravado |

A nota devolvida só é aceita se a chave dela for a chave pedida.

### Ambiente

`AUDITORIA_NFE_DFE_AMBIENTE` = `producao` ou `homologacao`. O endereço pode
ser trocado por `AUDITORIA_NFE_DFE_URL`, mas só para os hosts oficiais
(`www1.nfe.fazenda.gov.br`, `hom1.nfe.fazenda.gov.br`) ou loopback, que só os
testes usam. O servidor é sempre verificado; se a cadeia dele não estiver no
repositório do sistema operacional, ela entra por `AUDITORIA_NFE_DFE_CA_EXTRA`.
`cUFAutor` é sempre 29 (BA), porque a aba só trata destinatário da Bahia.

## Decisões de projeto

- **D-01** Consulta por chave, não varredura por NSU: é o que o pedido
  descreve e não exige guardar estado por cliente.
- **D-02** Certificado no pedido, não guardado: nenhum segredo novo em disco.
  O custo é reenviar o arquivo a cada busca.
- **D-03** O sistema não manifesta. Só relata o resumo.
- **D-04** A contagem local é por CNPJ de 14 dígitos e conta toda consulta que
  saiu daqui, inclusive a que ficou sem resposta. Outro sistema do cliente que
  use o mesmo serviço gasta a mesma cota e este sistema não tem como saber.
- **D-05** Permissão separada e funcionalidade desligada por padrão
  (constituição, III: permissão sensível não é concedida sozinha).
- **D-06** Chamadas em sequência, dentro do pedido HTTP, com tempo máximo por
  chamada (30 s por padrão). O lote para na primeira falha de rede.

## Pendências para a JB

- **P-01 Manifestação.** Sem a Ciência da Operação a SEFAZ entrega só o
  resumo. A JB quer que o sistema registre a ciência em nome do cliente? É um
  evento fiscal assinado com o certificado dele; prazos e obrigações que
  decorrem da ciência precisam ser confirmados pelo Fiscal antes.
- **P-02 Ambiente.** As notas de compra reais só existem em produção. Quem
  autoriza ligar `producao` no servidor?
- **P-03 Certificados.** Os arquivos ficam numa pasta de rede do escritório
  (spec 012, P-05). Quem vai usar a busca tem acesso ao `.pfx` e à senha de
  cada cliente?
- **P-04 Filiais.** Há clientes com nota destinada a filial e certificado da
  matriz? O campo "CNPJ consultado" cobre o caso, mas não foi visto com dado
  real.

## Critérios de aceite

- CA-01 O pedido montado segue o leiaute da NT (tpAmb, cUFAutor, CNPJ,
  consChNFe/chNFe, versão 1.01, sem prefixo de namespace).
- CA-02 Nota completa devolvida é importada e fica igual à mesma nota enviada
  por XML; o XML guardado é o que veio da SEFAZ.
- CA-03 Resumo, 137 e rejeições não gravam nota e trazem a explicação.
- CA-04 Chave inválida, repetida, já importada ou fora do escopo não gera
  consulta.
- CA-05 Nota devolvida com chave diferente da pedida é recusada.
- CA-06 Na 21ª consulta do mesmo CNPJ em uma hora, nada sai para a SEFAZ.
- CA-07 Depois de um 656 o lote para e o CNPJ fica 1 hora sem consultar.
- CA-08 Falha de rede para o lote; o resto fica "não consultada".
- CA-09 Certificado vencido, sem CNPJ, com senha errada ou de outro CNPJ-base
  é recusado antes de qualquer conexão.
- CA-10 Sem a variável de ambiente, a rota responde 409 e nada sai.
- CA-11 Sem `antecipacao.consultar_sefaz` ou sem `antecipacao.importar`, 403,
  com a tentativa na trilha de uso.
- CA-12 A senha e a chave privada não aparecem em banco, trilha, resposta nem
  mensagem de erro.
- CA-13 Destino fora dos hosts oficiais é recusado.
- CA-14 A trilha de consultas não aceita alteração nem exclusão.
