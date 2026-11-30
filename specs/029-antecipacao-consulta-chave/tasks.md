# Tasks — Spec 029 (Busca da NF-e na SEFAZ pela chave)

**Input**: `spec.md` e `plan.md` desta pasta. Padrão `main()` + `OK/FALHOU` do
repositório. Evidências em `validacao.md`.

## Fase 1 — Núcleo e cliente

- [x] B001 `core/nfe_distribuicao.py`: pedido `consChNFe` no leiaute da NT
  2014.002 e leitura da resposta (nota completa, resumo, 137, 656, serviço
  parado, rejeições com significado, resposta inválida), com teto de tamanho
  e sem entidade externa.
- [x] B002 `ferramentas/nfe_dfe.py`: ambiente pelas variáveis
  `AUDITORIA_NFE_DFE_*` (desligado por padrão), destino restrito aos hosts
  oficiais, conferência do certificado antes de conectar, CNPJ consultado do
  mesmo CNPJ-base e conexão mTLS.
- [x] B003 `tests/fixtures/nfe/sefaz_dfe_falsa.py` e
  `tests/test_nfe_distribuicao.py`.

## Fase 2 — Persistência

- [x] B004 `ferramentas/antecipacao_store.py`, schema 3: tabela
  `consulta_sefaz` append-only, registro da consulta e cota por hora com o
  bloqueio do 656.
- [x] B005 Casos novos em `tests/test_antecipacao_store.py` (cota, janela,
  bloqueio, imutabilidade, migração dos schemas 1 e 2).

## Fase 3 — Web e tela

- [x] B006 Permissão `antecipacao.consultar_sefaz` e ação na trilha de uso.
- [x] B007 `POST /api/antecipacao/chaves/buscar`; `sefaz` no catálogo; a
  importação manual e a da SEFAZ pela mesma função.
- [x] B008 Tela: formulário do certificado na subtela "Importar", resultado
  por chave com o resumo e o código da SEFAZ.
- [x] B009 `tests/test_web_antecipacao_sefaz.py`.

## Fase 4 — Documentação e regressão

- [x] B010 `README-servidor.md` (variáveis, limites e o que quem usa precisa
  saber) e `README.md` (lista de testes).
- [x] B011 Suíte completa, mutação e conferência da tela.

## Pendente (não é desta entrega)

- [ ] B012 Uma consulta real, com certificado de cliente, em produção: só com
  autorização da JB e do dono. Nada desta entrega falou com a SEFAZ.
- [ ] B013 Decisão da JB sobre registrar a ciência da operação (P-01).
- [x] B014 Deploy automático concluído em 30/11/2026, 14:31 UTC (`main` em
  `cdcc8eb`, PR #55): na VM, 118 testes aprovados, 2 pulados (Firebird) e 1 não
  aplicável; site conferido contra a `main`. Busca ligada em produção no
  mesmo dia, pelo drop-in `50-nfe-dfe.conf` do serviço
  (`AUDITORIA_NFE_DFE_AMBIENTE=producao`). A VM confia na cadeia do servidor
  da SEFAZ: não foi preciso `AUDITORIA_NFE_DFE_CA_EXTRA`. O drop-in não está
  na lista de arquivos que o deploy automático copia no backup.
- [ ] B016 Concessão de `antecipacao.consultar_sefaz`, pelo administrador.
- [x] B015 PR #53. Merge na `dev`, promoção para a `main` e ativação da busca em
  produção (`AUDITORIA_NFE_DFE_AMBIENTE=producao`) autorizados pela direção em
  30/11/2026; sem Linear. A primeira consulta real continua sem ter sido feita.
