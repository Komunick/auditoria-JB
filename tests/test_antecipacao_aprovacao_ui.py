"""Pergunta do "Aprovar nota" e reducao na tela da aba 11 (spec 033). Node opcional.

Relato de 10/12/2026: com os itens aguardando decisao, a pergunta dizia "O
valor de R$ 0,00 passa a contar no total a recolher". Agora, com pendencia, a
tela nao pergunta: diz o que falta. Sem pendencia, a pergunta leva o valor e,
quando ha, a reducao simulada com o prazo.
"""
from pathlib import Path
import shutil
import subprocess


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def main():
    raiz = Path(__file__).resolve().parents[1]
    aba = (raiz / "webui" / "antecipacao.js").read_text(encoding="utf-8")

    # O botao usa a pergunta nova e nao monta mais a frase com o total cru.
    checar("const pergunta = perguntaAprovacaoAntecipacao(nota);" in aba
           and 'confirmar("Aprovar a nota", pergunta.mensagem)' in aba,
           "o Aprovar nota deveria usar perguntaAprovacaoAntecipacao")
    checar("`O valor de ${dinheiro(nota.a_recolher)} passa a contar" not in aba,
           "a pergunta antiga (total cru, mesmo com pendencia) voltou")
    # Com pendencia, a tela marca o que falta decidir em vez de perguntar.
    trecho = aba[aba.index("const pergunta = perguntaAprovacaoAntecipacao(nota);"):]
    trecho = trecho[:trecho.index('confirmar("Aprovar a nota"')]
    checar("if (!pergunta.pode)" in trecho and "return;" in trecho
           and "!i.decisao" in trecho and '"ant-l-status"' in trecho,
           "com item sem decisao a tela deveria parar antes da pergunta")
    # A reducao aparece na nota e na lista, com escape.
    checar('id="ant-n-reducao"' in aba and 'id="ant-n-sem-reducao"' in aba
           and "esc(nota.reducao.com_reducao.texto)" in aba
           and "esc(n.reducao.com_reducao.texto)" in aba,
           "a nota e a lista deveriam mostrar a reducao simulada")

    node = shutil.which("node")
    if not node:
        print("PULADO - aprovacao UI: Node não instalado")
        return 0
    script = r'''
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const ctx = {console, Abas: {registrar() {}}, document: {querySelector: () => null}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('webui/antecipacao.js', 'utf8'), ctx);
const pergunta = (nota) => JSON.parse(vm.runInContext(
  'JSON.stringify(perguntaAprovacaoAntecipacao(' + JSON.stringify(nota) + '))', ctx));
const semReducao = {percentual: '20', valor: null, com_reducao: null, motivo: 'nao_credenciada', vencimento: '2026-11-25'};

// O relato: 14 itens aguardando decisao, total R$ 0,00. Nada de pergunta.
let r = pergunta({pendentes: 14, a_recolher: {centavos: 0, texto: 'R$ 0,00'}, reducao: semReducao});
assert.strictEqual(r.pode, false);
assert.ok(r.mensagem.startsWith('14 itens aguardam decisão'), r.mensagem);
assert.ok(r.mensagem.includes('R$ 0,00') && r.mensagem.includes('Aplicar aos selecionados'), r.mensagem);
assert.ok(!r.mensagem.includes('Confirma?') && !r.mensagem.includes('passa a contar'), r.mensagem);
r = pergunta({pendentes: 1, a_recolher: {centavos: 5000, texto: 'R$ 50,00'}, reducao: semReducao});
assert.strictEqual(r.pode, false);
assert.ok(r.mensagem.startsWith('1 item aguarda decisão e não entra na soma'), r.mensagem);

// Tudo decidido, sem reducao: a pergunta de sempre, com o valor somado.
r = pergunta({pendentes: 0, a_recolher: {centavos: 57569, texto: 'R$ 575,69'}, reducao: semReducao});
assert.deepStrictEqual(r, {pode: true,
  mensagem: 'O valor de R$ 575,69 passa a contar no total a recolher da empresa. Confirma?'});

// Simples credenciada: a pergunta leva a reducao e o prazo.
r = pergunta({pendentes: 0, a_recolher: {centavos: 13500, texto: 'R$ 135,00'},
  reducao: {percentual: '20', valor: {centavos: 2700, texto: 'R$ 27,00'},
            com_reducao: {centavos: 10800, texto: 'R$ 108,00'}, motivo: '', vencimento: '2026-11-25'}});
assert.strictEqual(r.pode, true);
assert.strictEqual(r.mensagem, 'O valor de R$ 135,00 passa a contar no total a recolher da empresa. '
  + 'Com a redução de 20% (simulação, pagando até 25/11/2026): R$ 108,00. Confirma?');

// Resposta antiga do servidor (sem o bloco da reducao) nao quebra a tela.
r = pergunta({pendentes: 0, a_recolher: {centavos: 100, texto: 'R$ 1,00'}});
assert.strictEqual(r.mensagem, 'O valor de R$ 1,00 passa a contar no total a recolher da empresa. Confirma?');
assert.strictEqual(vm.runInContext('textoReducaoAntecipacao({})', ctx), '');
'''
    feito = subprocess.run([node, "-e", script], cwd=raiz, capture_output=True,
                           text=True, encoding="utf-8")
    checar(feito.returncode == 0, feito.stderr or feito.stdout)
    print("OK - aprovacao UI: pergunta com o valor somado, pendencias e reducao")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
