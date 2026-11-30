# Plano — Spec 029 (Busca da NF-e na SEFAZ pela chave)

## Arquitetura

Mesma divisão da spec 027, com o transporte copiado da spec 008 (NFS-e).
Nenhuma dependência nova e nenhum processo novo. Quatro variáveis de ambiente
novas, todas opcionais; sem a primeira, a funcionalidade fica desligada.

| Camada | Arquivo | Papel |
|---|---|---|
| Núcleo | `core/nfe_distribuicao.py` | monta o pedido `consChNFe` e lê a resposta (NT 2014.002); sem rede |
| Cliente | `ferramentas/nfe_dfe.py` | ambiente, destino permitido, certificado, conexão mTLS |
| Persistência | `ferramentas/antecipacao_store.py` | tabela `consulta_sefaz` (schema 3) e a cota por hora |
| Web | `web/rotas_antecipacao.py` | `POST /api/antecipacao/chaves/buscar`; `sefaz` no catálogo |
| Tela | `webui/antecipacao.js` | formulário na subtela "Importar" |

O contexto TLS com o e-CNPJ é o de `ferramentas/nfse_sefin.py`
(`_contexto_tls`): a chave vai para um PEM cifrado com senha aleatória numa
pasta temporária privada e é apagada logo depois de carregada.

A importação de XML enviado à mão e a da nota vinda da SEFAZ passam pela mesma
função (`_importar_conteudo`). Não há segundo caminho de gravação.

## Protocolo

SOAP 1.1, como no exemplo da NT: `Content-Type: text/xml; charset=utf-8` e
`SOAPAction` `http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe/nfeDistDFeInteresse`.
Corpo: `distDFeInt` versão 1.01 com `tpAmb`, `cUFAutor` (29), `CNPJ` e
`consChNFe/chNFe`, sem prefixo de namespace. Resposta: `retDistDFeInt` com
`cStat`, `xMotivo` e, no 138, `loteDistDFeInt/docZip` (base64 de gzip) com o
atributo `schema` dizendo se é `procNFe` (nota completa) ou `resNFe` (resumo).

## Modelo de dados (`antecipacao.db`, schema 3)

`consulta_sefaz` — CNPJ consultado, chave, ambiente, situação, `cStat`,
`xMotivo` (até 255), impressão digital do certificado (SHA-256), quem pediu e
quando (UTC). Triggers: sem UPDATE e sem DELETE. Índice por CNPJ e momento.

A cota lê as linhas da última hora daquele CNPJ e ambiente:

- restantes = 20 − consultas da última hora;
- havendo um 656 na última hora, restantes = 0 até 1 hora depois dele.

Migração: `CREATE TABLE IF NOT EXISTS`. Banco dos schemas 1 e 2 ganha a tabela
na primeira abertura.

## Permissões e trilha de uso

- Slug novo `antecipacao.consultar_sefaz`, no grupo da aba 11, fora do padrão
  de usuário novo. A rota exige também `antecipacao.importar`.
- Ação nova na trilha de uso, categoria de processamento. O detalhe leva o
  CNPJ consultado, o ambiente e as contagens.

## Segurança

| Risco | Tratamento |
|---|---|
| Certificado do cliente em disco ou log | `.pfx` e senha só na memória do pedido; teste varre a pasta de dados e a trilha |
| Chamada a host errado | lista fechada de hosts oficiais mais loopback; `https` obrigatório |
| Servidor falso | verificação do servidor sempre ligada; CA extra só por variável |
| Bloqueio do CNPJ do cliente | cota local, parada no 656 e na falha de rede, no máximo 20 chaves por pedido |
| Resposta maliciosa | XML sem entidade nem rede; teto na resposta (10 MB) e no documento (5 MB); a chave devolvida tem de ser a pedida |
| Uso por quem não devia | permissão própria, desligada por padrão, tentativa negada na trilha |
| Texto do usuário no XML do pedido | só dígitos conferidos entram |

## Testes

- `tests/test_nfe_distribuicao.py` — pedido, leitura de cada tipo de resposta,
  certificado, destino, variáveis de ambiente e o cliente mTLS contra a SEFAZ
  falsa.
- `tests/test_antecipacao_store.py` — cota, janela de uma hora, bloqueio,
  imutabilidade e migração.
- `tests/test_web_antecipacao_sefaz.py` — acesso, fluxo completo, limites,
  paradas e sigilo.
- `tests/fixtures/nfe/sefaz_dfe_falsa.py` — servidor HTTPS em 127.0.0.1 com
  mTLS, que confere o leiaute do pedido e aplica as regras da NT.

## Deploy (do dono)

1. Nenhum pacote novo.
2. Para ligar: `AUDITORIA_NFE_DFE_AMBIENTE=producao` no drop-in do systemd e
   reiniciar. Sem isso, nada muda para quem usa.
3. Se a conexão falhar por cadeia de certificação do servidor, apontar
   `AUDITORIA_NFE_DFE_CA_EXTRA` para o PEM da cadeia. Não desligar a
   verificação.
4. Conceder `antecipacao.consultar_sefaz` a quem for usar.
