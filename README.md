# Auditoria Fiscal — Ferramentas (SPED, NF-e, SEFAZ)

Conjunto de ferramentas desktop (Windows) para auditoria e conferência fiscal.
As ferramentas compartilham um **núcleo comum** de leitura de
SPED Fiscal e XML de NF-e, indexado pela **chave de acesso de 44 dígitos**.

## Status

| # | Ferramenta | Situação |
|---|------------|----------|
| 1 | **Comparador SPED × SEFAZ** (notas faltantes) | ✅ funcional (app, aba 1) |
| 2 | **Comparador de versões de SPED** (diff campo a campo) | ✅ funcional (app, aba 2) |
| 3 | **Livro Digital de Conferência Fiscal** | ✅ funcional (app, aba 3) |
| 4 | **Extração de itens para auditoria tributária** | ✅ funcional (app, aba 4) |
| 5 | **Auditoria da tributação do cadastro de produtos (BA)** | ✅ funcional (app, aba 5) |
| 6 | **Conciliação Fiscal — Receita e DIMP (SEFAZ/BA)** | ✅ funcional (**somente web**, aba 6) |
| 7 | **Patrimônio — bens e responsabilidade** | ✅ funcional (**somente web**, aba 7) |
| 8 | **Emissão de NFS-e — Fase 1 (DPS sem envio)** | ✅ funcional (**somente web**, aba 8) |

O app desktop tem **cinco abas**: *Comparador SPED × SEFAZ*, *Comparar versões
de SPED*, *Livro de Conferência*, *Extração de Itens* e *Auditoria de Produtos*.
A **Conciliação Fiscal**, o **Patrimônio** e a **Emissão de NFS-e** existem
apenas na versão web, porque dependem do banco de permissões e da trilha de
auditoria do servidor.

## Emissão de NFS-e (aba 8, web) — Fase 1

Recebe a lista de cobranças de um cliente prestador do Simples (planilha-modelo
ou texto colado da conversa do WhatsApp), monta cada nota pelo **perfil de
emissão** do cliente, confere tudo, mostra o lote para revisão e, na
aprovação, gera a **DPS** do padrão nacional (leiaute v1.01). **Nada é
transmitido nesta fase**: a DPS sai para o ambiente de produção restrita,
validada no XSD oficial, e toda saída leva a marca "DPS NÃO TRANSMITIDA".
Spec, pesquisa do leiaute e pendências em `specs/006-emissao-nfse/`.

Quatro decisões estruturam a ferramenta:

- **Pendência não vira padrão.** O que depende de resposta da JB ou do Sistema
  Nacional (endereço do tomador, regime do Simples, tributos aproximados,
  registro no CNC) fica vazio no perfil, e perfil com pendência não gera DPS.
  O que a documentação oficial decide (quando a alíquota vai na DPS, faixa da
  série) é aplicado pelo sistema.
- **O que a escola mandou nunca é apagado.** Cada valor guarda de onde veio
  (célula da planilha ou linha do texto); a correção exige motivo e prevalece
  sem apagar o original; cada correção gera uma rodada nova de conferência.
- **Aprovação tudo ou nada.** Reserva das notas, numeração e DPS na mesma
  transação; a mesma nota não é aprovada duas vezes nem por aprovações
  simultâneas (índice único no banco); número de DPS nunca volta.
- **Sem rede.** O núcleo (`core/nfse*.py`) não importa nada de rede, e o teste
  web roda o fluxo inteiro com conexões para fora bloqueadas.

O XSD oficial (`dados/nfse/xsd/v1.01`) não é editado. O padrão da série nele
usa `^` e `$`, que no XML Schema são caracteres comuns; o validador corrige só
esse padrão, em memória, e um teste avisa se o governo mudar o arquivo.

### Permissões (5 slugs)

`aba.nfse` é o portão (e já mostra nomes de alunos e CPFs). Cada ação exige
cumulativamente a aba e o slug próprio: `nfse.perfis` (perfil e versões),
`nfse.importar` (importar, corrigir, reconferir, descartar lote em revisão),
`nfse.aprovar_emitir` (aprovar e gerar DPS, descartar lote aprovado) e
`nfse.exportar` (XML, zip e planilha-resumo). Usuário novo recebe só a aba.

## Conferência da base Fiscal (spec 017)

Em **Clientes → Importar → Base Fiscal**, envie a planilha de empresas em XLSX
para revisar documentos, regimes, responsáveis, contatos e duplicidades. Esse
bloco exige acesso a Clientes e a permissão de importar. A prévia conserva todas
as ocorrências e mostra sua aba, linha e célula de origem.

O layout principal distingue o responsável Fiscal do contato da empresa. A aba
ZERADAS indica empresas sem movimento, sem definir inatividade ou dispensar
obrigações. Busca e filtros ajudam a encontrar documentos pendentes e campos
ausentes; as contagens do arquivo ficam separadas do recorte exibido.

A conferência não grava clientes, carteiras ou tarefas. Para corrigir a origem,
ajuste sua planilha e envie novamente. Os fluxos existentes de importação de
senhas e coleta de certificados continuam separados. Limites e contrato em
[`specs/017-previa-base-fiscal/`](specs/017-previa-base-fiscal/).

Com a permissão adicional `clientes.exportar`, **Baixar relatório completo
(.xlsx)** gera uma cópia para revisão com todas as linhas, mesmo com filtros
ativos na tela. O relatório inclui resumo, conferência, duplicidades, origens e
uma aba **Correções** com campos vazios para anotar propostas. O arquivo é
conferido pelo SHA-256 da prévia antes da geração. As propostas são anotações
para a equipe e podem ser reenviadas para conferência na etapa seguinte;
o relatório não permite gravação direta no cadastro.
Nenhum responsável é associado automaticamente e nenhum cadastro é gravado.
Contrato e validação em
[`specs/019-relatorio-base-fiscal/`](specs/019-relatorio-base-fiscal/).

A etapa de **Correções e prévia de importação** (spec 020) recebe esse relatório
revisado junto da fonte original. Preencha as propostas na aba Correções sem
alterar as colunas originais: vazio preserva o valor anterior; `manter`/`ignorar`
resolvem duplicidades, e ignorar exige justificativa. A prévia distingue novas
empresas, cadastros existentes, conflitos, pendências e ocorrências ignoradas,
mostrando os valores anteriores, propostas e origem de cada alteração.

A consulta cadastral é somente leitura, sem migrar o banco. **Esta etapa não
grava empresas nem oferece confirmação de carga.** Regime, sem movimento e nomes
de responsáveis não são aplicados como características ou vínculos de usuários.
Uma confirmação de carga deve revalidar a fonte e o cadastro. Contratos e aceite:
[`specs/020-correcoes-previa-base-fiscal/`](specs/020-correcoes-previa-base-fiscal/).

A **Confirmação da importação** (spec 021) acrescenta uma ação separada para quem
tem `clientes.importar_base_fiscal`, além das permissões de Clientes e importar.
Depois de resolver pendências e conflitos, **Preparar importação** confere os dois
arquivos e mostra uma prévia atualizada. A pessoa revisa as quantidades e marca
o aceite antes de confirmar. Preparações duram 30 minutos e pertencem à sessão.

A confirmação relê os arquivos e consulta novamente o cadastro dentro da
transação. Inclui somente novas empresas, preserva as já cadastradas e registra
um recibo imutável com origem e decisões. Se o cadastro mudar, exige nova revisão;
se a operação for repetida, devolve o mesmo recibo sem duplicar empresas. Falhas
desfazem a carga inteira. A concessão da nova permissão é explícita para usuários
comuns; administradores seguem o acesso implícito existente.

Responsáveis, carteira, características fiscais e tarefas continuam dependendo
de configuração separada. A entrega foi preparada para validação local com dados
fictícios; a carga real exige aprovação da base e execução autorizada. Contratos:
[`specs/021-importacao-base-fiscal/`](specs/021-importacao-base-fiscal/).

## Patrimônio (aba 7, web)

Controla o que a empresa tem, **com quem está** e o que já aconteceu com cada
item. Três decisões estruturam a ferramenta:

- **A etiqueta é um contrato com o mundo físico.** `JBF-000001` é impressa e
  colada no equipamento, e o banco recusa qualquer tentativa de alterá-la —
  renumerar faria alguém ler o adesivo na mesa e encontrar outro bem.
- **Um responsável por vez, garantido pelo banco.** Um índice parcial único
  impede que duas atribuições simultâneas criem dois donos do mesmo notebook.
- **Bem não se exclui: dá-se baixa.** A baixa exige justificativa, é terminal
  e preserva todo o histórico. Excluir apagaria a vida de um patrimônio que
  existiu e foi usado por alguém.

Movimentações registradas: aquisição, atribuição, devolução, envio e retorno
de manutenção, empréstimo (home office), transferência de local e baixa. Cada
uma grava autor, data e motivo **na mesma transação** da mudança de situação.

O inventário funciona por sessão e **congela** a lista de bens no momento da
abertura — item cadastrado depois entra só na conferência seguinte, senão a
taxa de localização mudaria sozinha no meio do trabalho.

Saídas: relação em Excel (com os filtros da tela) e **termo de
responsabilidade em PDF** para o colaborador assinar.

### Por que não reusamos o sistema da Brazil Transports

O `controle-patrimonial` da Brazil resolve um problema de transportadora —
EPI, turno de motorista, inspeção de veículo, assinatura em campo — e já tem
destino definido no plano de unificação daquela empresa. Uma contabilidade
não entrega botina de segurança. O que se aproveitou foi conhecimento de
domínio, não código.

### Permissões (6 slugs)

`aba.patrimonio` é o portão; toda ação exige **cumulativamente** a aba e o
slug próprio: `patrimonio.cadastrar`, `patrimonio.movimentar`,
`patrimonio.baixar`, `patrimonio.inventariar` e `patrimonio.exportar`.

A **baixa tem slug próprio** de propósito: quem move um equipamento de sala
não deveria, pelo mesmo direito, encerrar a vida dele. Usuário novo recebe só
a aba.

## Conciliação Fiscal — Receita e DIMP (aba 6, web)

Importa os relatórios da **Malha Fiscal da SEFAZ/BA** em `.xlsx` — layouts
**Quadro 50-5** e **Quadro 50-3/DIMP** — e concilia a receita **declarada**
contra a **calculada**, com e sem substituição tributária, além dos movimentos
**DIMP** por instituição financeira.

Como funciona, em uma frase por etapa:

- **Importação**: envie um ou vários arquivos. O layout, o CNPJ e a
  competência saem do **conteúdo**; o nome do arquivo não decide nada.
- **Deduplicação**: o mesmo arquivo com outro nome é reconhecido pelo
  **SHA-256** e marcado como duplicado, sem criar registro novo.
- **Retificação**: um arquivo *diferente* para uma competência que já existe
  entra como **versão candidata** e abre **conflito**. A versão vigente nunca
  é sobrescrita automaticamente.
- **Revisão**: toda competência nasce *Em revisão*. Aprovar exige permissão
  própria e é **impedido** enquanto houver bloqueio ou conflito em aberto.
- **Rastreabilidade**: cada valor mostra a **aba e a célula** de onde saiu, ou
  a **fórmula** e os fatos de origem quando é derivado. O arquivo original
  pode ser baixado a qualquer momento.
- **Saídas**: consolidado auditável com 8 abas, e preenchimento de uma
  **cópia** da planilha-mestre para um CNPJ.

### Semântica de "não PIX"

O campo `total_nao_pix` é **Total DIMP menos PIX**. Ele inclui voucher,
transferência e outras operações — chamá-lo simplesmente de "cartão" é
incorreto, e o consolidado registra essa ressalva nos metadados.

No **Quadro 50-5** não existe bloco DIMP: PIX e não-PIX ficam **não
informados** (célula vazia), nunca `R$ 0,00`. Ausência e zero são coisas
diferentes.

### Permissões (8 slugs)

`aba.conciliacao` é o portão da ferramenta; toda ação exige **cumulativamente**
a aba e o slug próprio: `conciliacao.importar`, `conciliacao.revisar`,
`conciliacao.aprovar`, `conciliacao.resolver_excecao`, `conciliacao.exportar`,
`conciliacao.preencher_modelo` e `conciliacao.incluir_pendentes`.

Usuário novo recebe, por sugestão da tela de administração, apenas **a aba e
importar**. Decidir e gerar saída oficial exigem liberação explícita.

### Limites de upload

Só `.xlsx`, no máximo **50 MB por arquivo** (`AUDITORIA_CONCILIACAO_MAX_UPLOAD_MB`),
100 arquivos e 500 MB por lote. O pacote é validado **antes** do openpyxl:
macro, vínculo externo, caminho inseguro, excesso de entradas e razão de
compressão abusiva são recusados.

## Auditoria de Produtos (aba 5)

Importa a base do **cadastro de produtos** do cliente (xlsx, xls, csv, txt ou
**banco Firebird `.fdb`** de ERP — ver abaixo, com detecção automática de
colunas) e audita a tributação de cada item contra
as bases legais da pasta `dados/`: **Anexo I do RICMS/BA** (substituição
tributária, via CEST/NCM/descrição), TIPI, monofásicos, isenções, reduções de
base e diferimento. Aponta, por exemplo, produto de ST vendido como tributado
(e vice-versa), NCM/CEST/CST inválidos e alíquota inconsistente. Depois é
possível **corrigir** os itens (selecionados ou todos os de alta confiança),
**exportar o relatório** em Excel e **gerar uma nova base** corrigida no mesmo
layout do arquivo original (pronta para reimportar no sistema do cliente).

> As bases legais ficam em arquivos CSV editáveis na pasta `dados/`
> (ao lado do `.exe`, em `%LOCALAPPDATA%\AuditoriaFiscal\dados` ou na raiz do
> projeto). Para atualizar Anexo I, TIPI, alíquota padrão etc., basta editar
> esses arquivos — **sem alterar código**. Veja `dados/LEIA-ME.txt`.

### Leitura de banco Firebird (.FDB) — cadastro vindo de ERP

Muitos ERPs do comércio (ex.: **Symac**) guardam o cadastro em bancos
**Firebird** (`.fdb`). Na versão **web**, a Auditoria de Produtos aceita o
`.fdb` direto: enviado o arquivo, o servidor lista as **tabelas** (nome + nº de
linhas) e o usuário **escolhe** qual contém os produtos; as colunas são
mapeadas automaticamente pelas mesmas palavras-chave da planilha (código, NCM,
CEST, CFOP, CST, alíquota). A *nova base corrigida* sai em **CSV** (o `.fdb` do
cliente nunca é reescrito).

O leitor é uma **capacidade compartilhada do site** (`core/fdb_reader.py`) —
qualquer ferramenta pode abrir um `.fdb`. Ele descobre sozinho um login de
leitura mesmo quando o `SYSDBA`/dono colidem com um *role* de mesmo nome (comum
nesses bancos): tenta `SYSDBA` direto e, se colidir, usa o dono ou um usuário
com `GRANT` de `SELECT` (no Symac, o `SYMAC`).

**Isolamento e limites (segurança).** O Firebird 2.5 embedded é EOL e roda
dentro do processo; abrir um `.fdb` de terceiro tem risco. Por isso **toda
leitura roda num processo filho dedicado** (`sys.executable core/fdb_reader.py
…`): um arquivo corrompido derruba só o filho — vira erro tratado na tela, não
uma queda do site — e cada leitura tem seu próprio processo (o motor embedded
não é *thread-safe*). A leitura é **limitada a 200 000 linhas** por tabela
(evita OOM; ajustável por `AUDITORIA_FB_MAX_LINHAS`) e a contagem de linhas na
escolha da tabela é limitada (mostra `1000+`) para não varrer tabelas enormes.
**Desempenho**: tabelas de ERP têm dezenas/centenas de colunas, mas a auditoria
usa ~9 — os campos são mapeados pelos nomes das colunas (barato) e só as
colunas necessárias são lidas, em vez da tabela inteira (numa tabela de 100 mil
linhas × 40 colunas, isso levou a importação de ~45 s para ~13 s).
O `firebird.conf` empacotado fixa `ExternalFileAccess = None` e
`UdfAccess = None` — um `.fdb` malicioso não alcança o disco nem carrega
bibliotecas nativas.

**Requer o motor Firebird 2.5 embedded** (não instala Firebird na máquina):
baixe o zip oficial **`Firebird-2.5.9.x_x64_embed.zip`** e extraia em
`vendor/firebird25/` (deve conter `fbembed.dll`). Ao baixar de novo, repita o
endurecimento do `firebird.conf` acima (`ExternalFileAccess`/`UdfAccess =
None`) — a pasta `vendor/` não é versionada. O driver Python é o `fdb` (no
`requirements.txt`). Sem esses dois, a opção `.fdb` avisa que o motor não está
disponível — o resto do sistema segue funcionando. Variáveis de ambiente:
`AUDITORIA_FB_HOME` (pasta do embedded), `AUDITORIA_FB_CHARSET` (padrão
`WIN1252`; use `ISO8859_1`/`UTF8` se o banco reclamar de transliteração),
`AUDITORIA_FB_MAX_LINHAS` (teto de linhas).

No **Livro de Conferência**, importe o **SPED Fiscal** do cliente (por padrão,
somente as **notas de entrada**) ou uma pasta de XMLs; marque cada nota como
*conferida*, registre *observações* e filtre por pendentes/conferidas. O estado
é salvo em SQLite (`%LOCALAPPDATA%\AuditoriaFiscal\conferencia.db`),
persistindo entre sessões.

- **DANFE a partir do SPED**: o DANFE (PDF) é gerado a partir do **XML** da
  NF-e. Na fonte SPED, informe a pasta com os XMLs no campo **"XMLs p/
  DANFE"** — cada XML é **vinculado à sua nota pela chave de acesso** (busca
  recursiva na pasta). Se a pasta não for informada e o usuário pedir um
  DANFE, o sistema pergunta a pasta na hora e faz o vínculo de todas as notas.
- **Composição fiscal por CFOP → CST → alíquota**: painel abaixo da tabela
  mostra, para a nota selecionada, o valor total e cada agrupamento com valor
  contábil, base de cálculo, alíquota (`20,50%`) e valor do ICMS
  (`R$ 1.234,56`), sem misturar alíquotas diferentes do mesmo CFOP/CST.
  Divergências entre a soma dos grupos e o total (ou entre base × alíquota e
  o imposto) geram **alertas** — nunca bloqueio, pois podem decorrer de
  redução de base, diferimento, ST ou arredondamento (`core/composicao_fiscal.py`).
- **Correção de CFOP/CST/alíquota** (botão *Corrigir campo fiscal...*): com
  confirmação, motivo e usuário; opcionalmente **em lote** para todas as
  notas com o mesmo valor (registrada como correção *automática*). O valor
  original **nunca é apagado**: a trilha (original → corrigido, campo,
  usuário, data/hora, tipo, motivo, inconsistência, status) fica na tabela
  `correcao` do SQLite. A **precedência é centralizada** em
  `core/correcoes.py` (corrigido quando existir; senão o original) e vale
  para a tela, os PDFs e o SPED. Valores corrigidos aparecem em dourado com
  o original no tooltip.
- **Livro Fiscal (PDF)**: todas as notas carregadas, já corrigidas, na ordem
  CFOP → Valor Contábil → Base de Cálculo → Alíquota → Valor do ICMS, com a
  observação/inconsistência abaixo dos valores, **sem data de conferência** e
  sem separar o cabeçalho da nota dos seus valores entre páginas.
- **Carta de Inconsistências (PDF)**: somente notas com observação e/ou
  correção — identificação pelo número e emitente, detalhamento **por
  alíquota**, descrição da inconsistência e correções sem metadados internos.
- **SPED Fiscal corrigido**: reescreve o arquivo SPED importado aplicando as
  correções de CFOP/CST nos **C170**, reagrupando os **C190** (grupos que
  coincidem são mesclados, sem duplicidade) e recalculando os contadores
  (C990/9900/9999). O leiaute e os registros não tratados são preservados
  byte a byte; o arquivo original nunca é sobrescrito. **Limitação
  documentada**: correções de *alíquota* não vão ao SPED (afetariam a
  apuração E110) — são listadas para tratamento com o responsável fiscal.

> O sistema não possui autenticação de usuários: o "usuário responsável" da
> correção é o nome informado no diálogo (padrão: usuário do Windows).

> A leitura da relação da SEFAZ (item 1) usa **detecção automática de colunas** —
> validada contra o formato real do cliente (aba "Arquivo Sefaz").
>
> Na extração (item 4), o SPED só traz itens das notas que têm registro **C170**
> (tipicamente NF-e de entrada, modelo 55). Vendas em **NFC-e (modelo 65)** não
> têm C170 — para o detalhe de itens dessas, use os **XMLs** como fonte.

## Filtro "Considerar apenas documentos de entrada no SPED"

As quatro ferramentas que leem SPED permitem restringir a análise aos
**documentos de entrada** (opção com esse texto na própria tela):

| Aba | Onde fica a opção | Padrão |
|---|---|---|
| 1 · SPED × SEFAZ | checkbox na seleção de arquivos | **marcada** (a relação da SEFAZ só traz entradas) |
| 2 · Comparar SPEDs | checkbox na seleção de arquivos | desmarcada (todas as operações) |
| 3 · Livro de Conferência | checkbox (habilita ao escolher a fonte SPED) | **marcada** (conferência foca as entradas) |
| 4 · Extração de Itens | operação **"Apenas entradas"** com fonte SPED | "Todas" |

- **Classificação** (dados do próprio SPED, nesta ordem): `IND_OPER` do C100
  (0 = entrada, 1 = saída); sem `IND_OPER`, decide pelo **CFOP** dos itens
  (1/2/3 = entrada, 5/6/7 = saída); sem nenhuma informação, a nota é mantida.
- Com o filtro ativo, telas e relatórios Excel indicam
  **"Filtro aplicado: somente documentos de entrada no SPED"** e os totais
  refletem apenas os documentos incluídos.
- Se nenhum documento de entrada for localizado, o sistema avisa:
  *"Nenhum documento de entrada foi localizado no SPED para os filtros
  selecionados."* — nada de resultado vazio sem explicação.
- Com a opção desmarcada, o comportamento padrão é mantido (todos os
  documentos elegíveis da regra geral). Critério e textos centralizados em
  `core/filtro_sped.py`.

## Estrutura

```
auditoria-fiscal/
├── executar.py                 # inicia o app desktop
├── requirements.txt
├── amostras/                   # coloque aqui os arquivos de exemplo
├── dados/                      # bases legais editaveis (item 5)
│   ├── anexo1_ba.csv           # Anexo I RICMS/BA (ST) — amostra CEST/NCM
│   ├── ncm_tipi.csv            # TIPI (ativa validacao com 1000+ linhas)
│   ├── monofasico.csv          # combustiveis (ICMS monofasico)
│   ├── isencao_ba.csv          # isencoes BA
│   ├── reducao_base_ba.csv     # reducoes de base BA
│   ├── diferimento_ba.csv      # diferimento BA
│   ├── parametros.json         # UF, aliquota interna padrao
│   └── LEIA-ME.txt             # como atualizar as bases sem mexer no codigo
├── src/auditoria_fiscal/
│   ├── core/                   # nucleo compartilhado
│   │   ├── modelos.py          # NotaFiscal, ItemNota, Participante...
│   │   ├── sped_parser.py      # leitor do SPED Fiscal (EFD ICMS/IPI)
│   │   ├── filtro_sped.py      # filtro "apenas documentos de entrada"
│   │   ├── nfe_xml.py          # leitor de XML da NF-e (4.00)
│   │   ├── composicao_fiscal.py# agrupamento CFOP -> CST -> aliquota (item 3)
│   │   ├── correcoes.py        # correcoes com auditoria e precedencia (item 3)
│   │   ├── sefaz_relacao.py    # leitor da relacao da SEFAZ (flexivel)
│   │   ├── cadastro_produtos.py# leitor/regravador da base de produtos (item 5)
│   │   ├── fdb_reader.py       # leitor de banco Firebird (.fdb) — compartilhado
│   │   ├── base_legal.py       # carga das bases legais de dados/ (item 5)
│   │   └── utils.py            # conversoes (decimal BR, data, encoding)
│   ├── ferramentas/
│   │   ├── comparador_sped_sefaz.py   # motor do item 1
│   │   ├── relatorio_excel.py         # relatorio de conferencia (item 1)
│   │   ├── comparador_sped_sped.py    # motor do item 2 (diff)
│   │   ├── relatorio_diff_excel.py    # relatorio de diff (item 2)
│   │   ├── conferencia_store.py       # persistencia SQLite (item 3, + correcoes)
│   │   ├── danfe.py                   # geracao de DANFE do XML (item 3)
│   │   ├── livro_fiscal.py            # Livro Fiscal em PDF (item 3)
│   │   ├── livro_inconsistencias.py   # Carta de Inconsistencias em PDF (item 3)
│   │   ├── sped_corrigido.py          # SPED com correcoes aplicadas (item 3)
│   │   ├── extracao_itens.py          # extracao de itens (item 4)
│   │   ├── auditoria_produtos.py      # motor de auditoria (item 5)
│   │   ├── correcao_produtos.py       # correcoes + historico (item 5)
│   │   └── relatorio_produtos.py      # relatorio Excel (item 5)
│   └── ui/
│       ├── app.py                     # janela principal (abas)
│       ├── comparador_widget.py       # aba do item 1
│       ├── diff_widget.py             # aba do item 2
│       ├── conferencia_widget.py      # aba do item 3
│       ├── extracao_widget.py         # aba do item 4
│       └── produtos_widget.py         # aba do item 5
└── tests/                      # testes com dados sinteticos
```

## Como executar

```powershell
# a partir da pasta do projeto
.\.venv\Scripts\python.exe executar.py
```

## Rodar os testes

A agenda de tarefas suporta início fixo no mês seguinte, várias ocorrências
mensais e rotinas sem vencimento. Os contratos e critérios estão na
[extensão 014 da spec 013](specs/014-agenda-periodos-sem-vencimento/spec.md).
O `clientes.db` passa ao schema 3 por migração aditiva e transacional; tarefas
existentes recebem ocorrência 1, preservando IDs e eventos. Antes de implantar,
faça backup consistente do diretório de dados. Não execute a versão anterior
sobre o schema 3: seu migrador não conhece a nova chave de ocorrências e ela não
compreende as regras novas. Para recuperação, priorize corrigir para frente ou
use o procedimento de restauração autorizado, preservando uma cópia dos dados
posteriores ao backup.

Validação específica: `test_regras_vencimento.py`, `test_tarefas.py`,
`test_tarefas_store.py`, `test_alertas_email.py`, `test_relatorio_tarefas.py`,
`test_web_agenda_periodos.py`, `test_web_tarefas.py` e `test_tarefas_ui.py`.
O catálogo fiscal real continua fora do Git; cadastros sem aplicabilidade
definida devem permanecer inativos até a configuração pelo escritório.

```powershell
# nucleo e ferramentas (dados sinteticos)
.\.venv\Scripts\python.exe tests\test_nucleo.py       # leitor SPED
.\.venv\Scripts\python.exe tests\test_xml.py          # leitor XML NF-e
.\.venv\Scripts\python.exe tests\test_comparador.py   # item 1
.\.venv\Scripts\python.exe tests\test_diff_sped.py    # item 2
.\.venv\Scripts\python.exe tests\test_conferencia.py  # item 3 (persistencia)
.\.venv\Scripts\python.exe tests\test_danfe.py        # item 3 (DANFE do XML)
.\.venv\Scripts\python.exe tests\test_associar_xml.py # item 3 (XML x SPED por chave)
.\.venv\Scripts\python.exe tests\test_livro_inconsistencias.py  # item 3 (livro PDF)
.\.venv\Scripts\python.exe tests\test_composicao_fiscal.py  # item 3 (CFOP/CST/aliquota)
.\.venv\Scripts\python.exe tests\test_correcoes.py          # item 3 (correcoes/auditoria)
.\.venv\Scripts\python.exe tests\test_livro_fiscal.py       # item 3 (Livro Fiscal PDF)
.\.venv\Scripts\python.exe tests\test_sped_corrigido.py     # item 3 (SPED corrigido)
.\.venv\Scripts\python.exe tests\test_extracao.py     # item 4
.\.venv\Scripts\python.exe tests\test_filtro_entradas.py  # filtro de entradas (SPED)
.\.venv\Scripts\python.exe tests\test_cadastro_produtos.py   # item 5 (leitor da base)
.\.venv\Scripts\python.exe tests\test_base_legal.py          # item 5 (bases legais)
.\.venv\Scripts\python.exe tests\test_auditoria_produtos.py  # item 5 (motor + correcao)
.\.venv\Scripts\python.exe tests\test_relatorio_produtos.py  # item 5 (relatorio)
.\.venv\Scripts\python.exe tests\test_ui_smoke.py     # interface (5 abas)

# versao web (sobe o app com TestClient; dados_web isolado no temp)
.\.venv\Scripts\python.exe tests\test_web_conferencia.py  # plataforma + item 3
.\.venv\Scripts\python.exe tests\test_web_comparador.py   # item 1 na web
.\.venv\Scripts\python.exe tests\test_web_diff.py         # item 2 na web
.\.venv\Scripts\python.exe tests\test_web_extracao.py     # item 4 na web
.\.venv\Scripts\python.exe tests\test_web_produtos.py     # item 5 na web
.\.venv\Scripts\python.exe tests\test_web_produtos_fdb.py # item 5 via .FDB (pula sem Firebird)
.\.venv\Scripts\python.exe tests\test_fdb_reader.py       # leitor de .FDB (pula sem Firebird)
.\.venv\Scripts\python.exe tests\test_web_permissoes.py   # permissoes + historico
.\.venv\Scripts\python.exe tests\test_web_nfse.py         # aba 8 na web (fluxo, permissoes, sem rede)
.\.venv\Scripts\python.exe tests\test_web_antecipacao.py  # aba 11 na web (acesso, importacao, revisao, saidas)

# Antecipacao e DIFAL do ICMS-BA (aba 11): nucleo e banco
.\.venv\Scripts\python.exe tests\test_antecipacao_ba.py    # formulas dos exemplos, pendencias, tabela, chave e leitor
.\.venv\Scripts\python.exe tests\test_antecipacao_store.py # duplicidade, revisao, aprovacao, totais e trilha
.\.venv\Scripts\python.exe tests\test_antecipacao_total.py # antecipacao total (ST com MVA): exemplo do Fiscal, tabela de MVA, totais e web
.\.venv\Scripts\python.exe tests\test_nfe_distribuicao.py  # busca na SEFAZ pela chave: pedido, resposta, certificado e cliente (SEFAZ falsa)
.\.venv\Scripts\python.exe tests\test_web_antecipacao_sefaz.py # busca pela chave na web: acesso, limites e sigilo
.\.venv\Scripts\python.exe tests\test_tour_ui.py           # aviso de novidade na Central e tour da aba 11 (usa Node)
.\.venv\Scripts\python.exe tests\test_antecipacao_reducao_nota.py  # reducao de 20% na nota e nota com item sem decisao
.\.venv\Scripts\python.exe tests\test_antecipacao_aprovacao_ui.py # pergunta do Aprovar nota e reducao na tela (usa Node)
.\.venv\Scripts\python.exe tests\test_antecipacao_origem_bahia.py # nota da Bahia sem conta e filtros da lista
.\.venv\Scripts\python.exe tests\test_antecipacao_filtros_ui.py  # area de filtros e origem na tela

# Emissao de NFS-e (aba 8): nucleo, banco e saidas
.\.venv\Scripts\python.exe tests\test_documentos_br.py    # CPF, CNPJ, decimal e pacote xlsx compartilhados
.\.venv\Scripts\python.exe tests\test_nfse.py             # perfil, pendencias, regra da aliquota
.\.venv\Scripts\python.exe tests\test_nfse_entrada.py     # planilha-modelo e texto colado
.\.venv\Scripts\python.exe tests\test_nfse_conferencia.py # catalogo de apontamentos
.\.venv\Scripts\python.exe tests\test_nfse_dps.py         # DPS v1.01 contra o XSD oficial
.\.venv\Scripts\python.exe tests\test_nfse_store.py       # banco, aprovacao tudo ou nada, concorrencia
.\.venv\Scripts\python.exe tests\test_relatorio_nfse.py   # planilha-modelo, resumo e zip
.\.venv\Scripts\python.exe tests\benchmark_nfse.py        # SC-010 (fora da suite: mede tempo)

# validacoes com o SPED real (ajuste o caminho nos scripts)
.\.venv\Scripts\python.exe tests\validacao_real.py    # pipeline item 1
.\.venv\Scripts\python.exe tests\diff_real.py         # item 2 em escala real
```

## Gerar o .exe (executável Windows)

```powershell
.\empacotar.ps1
```

Gera um único arquivo **`dist\AuditoriaFiscal.exe`** (~85 MB), sem necessidade de
Python instalado — é só dar duplo clique. O script usa PyInstaller com
`--collect-all brazilfiscalreport` para incluir as fontes usadas na geração do
DANFE e `--add-data "dados;dados"` para embutir as bases legais da auditoria de
produtos. Para atualizar as bases sem gerar novo `.exe`, coloque uma pasta
`dados/` ao lado do executável (ou em `%LOCALAPPDATA%\AuditoriaFiscal\dados`) —
ela tem prioridade sobre a versão embutida. (O `.exe` e as pastas
`build/`/`dist/` não são versionados.)

## Registros do SPED lidos

`0000` (identificação) · `0150` (participantes) · `0200` (produtos/NCM) ·
`C100` (nota) · `C170` (itens). Demais registros são ignorados com segurança.

## Central operacional (spec 016)

O início da plataforma web reúne prioridades, fila de tarefas e distribuição de
pendências por responsável. Os filtros permitem consultar cliente, setor,
responsável efetivo, competência e texto. A competência começa vazia para incluir
também pendências antigas. Os números consideram todo o conjunto autorizado e
filtrado; escolher um cartão altera somente a fila exibida, sem recalcular os
indicadores para essa categoria.

"Abrir tarefa" usa o detalhe e as permissões existentes. A lista completa e a
exportação Excel mantêm os filtros selecionados. Sem vencimento não significa
atraso, e conclusão com conferência exigida continua como pendência operacional.
A distribuição por responsável mostra a carga atual, incluindo substituições,
sem avaliar produtividade histórica.

A navegação agrupa Gestão, ferramentas e Sistema. Quem não acessa Tarefas mantém
seus atalhos permitidos. A importação de carteira mostra as etapas de escolha do
arquivo, conferência e conclusão, preservando a prévia e a confirmação existentes.

Esta versão não altera schema, não importa a carteira real e não configura
integrações externas. Contratos e critérios estão em
[`specs/016-central-operacional/`](specs/016-central-operacional/).
