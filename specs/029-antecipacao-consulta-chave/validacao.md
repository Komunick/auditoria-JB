# Validação — Spec 029 (Busca da NF-e na SEFAZ pela chave)

Ambiente: Windows 11, Python 3.11, venv do checkout principal. Base: branch
`027-antecipacao-icms-ba` em `c3083a1`. Data: 30/11/2026.

**Nenhuma consulta foi feita à SEFAZ de verdade.** Tudo abaixo rodou contra
uma SEFAZ falsa em 127.0.0.1, com certificados de teste gerados na hora.

## Critérios de aceite

| Critério | Verificação | Resultado |
|---|---|---|
| CA-01 leiaute do pedido | `test_nfe_distribuicao.py`; a SEFAZ falsa recusa (215) pedido fora da ordem, sem a versão 1.01 ou sem o `SOAPAction` | Passou |
| CA-02 nota completa importada | `test_web_antecipacao_sefaz.py`: R$ 157,92 no exemplo de SP; memória igual à da mesma nota enviada por XML; arquivo guardado igual, byte a byte, ao devolvido | Passou |
| CA-03 resumo, 137 e rejeições | núcleo e web: nada gravado, sem arquivo, com a explicação | Passou |
| CA-04 sem consulta desnecessária | web: de 8 chaves coladas, só 3 foram à SEFAZ | Passou |
| CA-05 chave trocada | núcleo, cliente e web | Passou: resposta inválida, nada importado |
| CA-06 limite de 20 por hora | banco (relógio controlado) e web (20 consultas reais na SEFAZ falsa, a 21ª não sai) | Passou |
| CA-07 bloqueio depois do 656 | banco e web | Passou: o lote para e o pedido seguinte não sai |
| CA-08 falha de rede | cliente (tempo esgotado, HTTP 500, servidor parado) e web | Passou: o resto fica "não consultada" |
| CA-09 certificado recusado | cliente e web: senha errada, arquivo qualquer, vencido, ainda não válido, sem CNPJ, de AC, sem chave, outro CNPJ-base | Passou; nada saiu |
| CA-10 desligada por padrão | cliente e web | Passou: 409 e nenhum pedido |
| CA-11 permissões | web: sem login 401; sem `consultar_sefaz` 403; sem `importar` 403; tentativas na trilha | Passou |
| CA-12 sigilo | web: senha fora da trilha de uso; nenhum arquivo da pasta de dados contém a senha, o `.pfx` ou chave privada; sem sobra da pasta temporária | Passou |
| CA-13 destino | cliente e web: host parecido, `http`, outro domínio e URL vazia recusados | Passou |
| CA-14 trilha imutável | banco: UPDATE e DELETE recusados pelo trigger | Passou |

## Regressão

| | Resultado |
|---|---|
| Suíte completa (120 scripts `tests/test_*.py`) | 118 OK, 2 pulados (Firebird), 0 falhas |
| Base antes da spec (`c3083a1`) | 116 OK, 2 pulados, 0 falhas |

## Os testes pegam o erro?

Quinze alterações erradas, uma por vez, com o arquivo restaurado depois.
Treze foram detectadas:

1. aceitar nota de outra chave;
2. aceitar resumo de outra chave;
3. tratar o 656 como rejeição comum;
4. aceitar qualquer host;
5. ligar a busca em produção por padrão;
6. aceitar certificado vencido;
7. aceitar CNPJ de outra empresa;
8. ignorar o bloqueio do 656;
9. ignorar o limite por hora;
10. continuar depois da falha de rede;
11. consultar chave já importada;
12. buscar sem a permissão de importar;
13. não gravar a consulta na trilha.

As outras duas não mudavam o comportamento e foram descartadas: tirar a
segunda conferência de tamanho do documento (a descompressão já para no
teto) e uma variação que nunca era verdadeira.

## Tela

Chromium sem interface gráfica, servidor local (127.0.0.1) com banco
descartável e a SEFAZ falsa:

- a área da busca aparece com o ambiente ligado (o caso desligado foi
  conferido pela API, não na tela);
- sem senha, a tela avisa e não envia; com tudo preenchido, pede confirmação
  dizendo o ambiente e o limite;
- cinco chaves coladas: duas importadas (R$ 157,92 e R$ 236,88), uma só com
  o resumo e a explicação, uma não localizada (137) e uma fora do escopo;
- o campo da senha é limpo assim que o pedido sai;
- as notas importadas aparecem na lista e abrem com a memória de cálculo;
- 1440 px e 390 px, sem rolagem horizontal da página e sem erro de JavaScript.

## Não testado

- **A SEFAZ de verdade.** O pedido segue o leiaute e o exemplo da NT, mas só
  uma consulta real prova que o serviço o aceita e que o servidor é confiado
  pelo sistema operacional da VM (pode ser preciso `AUDITORIA_NFE_DFE_CA_EXTRA`).
- **Certificado real.** Os de teste têm o CNPJ no formato da ICP-Brasil, mas
  a cadeia é de mentira.
- **Nota destinada a filial com certificado da matriz** (P-04).
- **Volume e demora.** A SEFAZ falsa responde na hora; com 20 chaves e o
  serviço lento, o pedido pode levar minutos.
- Nada foi implantado.

## Riscos

- O usuário pode esperar a nota completa e receber só o resumo. A tela e o
  README explicam; a decisão sobre a manifestação é da JB (P-01).
- Outro programa do cliente usando o mesmo serviço pode levar ao bloqueio
  mesmo com a contagem local.
