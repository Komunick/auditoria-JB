"""Novidades da Central e tour da aba 11 (spec 031). Node opcional.

Confere, sem navegador: quem ve o aviso, a dispensa por usuario, a tolerancia
a navegador sem armazenamento, a posicao da caixa do tour, os passos (cada
alvo e cada subtela existem na tela) e a ordem dos scripts.
"""
from pathlib import Path
import re
import shutil
import subprocess


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def main():
    raiz = Path(__file__).resolve().parents[1]
    web = raiz / "webui"
    index = (web / "index.html").read_text(encoding="utf-8")
    inicio = (web / "inicio.js").read_text(encoding="utf-8")
    aba = (web / "antecipacao.js").read_text(encoding="utf-8")
    tour = (web / "tour.js").read_text(encoding="utf-8")

    # Ordem dos scripts: tour.js depois do app.js (usa Sessao, Abas e esc) e
    # antes do inicio.js (que desenha o aviso).
    ordem = re.findall(r'<script src="([^"]+)"></script>', index)
    checar("tour.js" in ordem, "index.html deveria carregar tour.js")
    checar(ordem.index("app.js") < ordem.index("tour.js") < ordem.index("inicio.js"),
           f"ordem dos scripts: {ordem}")
    checar(ordem.count("tour.js") == 1, "tour.js carregado uma vez")

    # A Central tem o lugar do aviso antes do painel e manda desenhar.
    checar(inicio.index('id="inicio-novidades"') < inicio.index('id="inicio-central"'),
           "o aviso fica acima do painel da Central")
    checar("Novidades.montar(novidades)" in inicio, "a Central deveria montar as novidades")
    checar('id="ant-tour"' in aba
           and '$("ant-tour").addEventListener("click", iniciarTourAntecipacao)' in aba,
           "a aba 11 deveria ter o botao do tour")
    # O tour nao grava nem envia nada: nenhum passo chama a API.
    bloco = aba[aba.index("const TOUR_ANTECIPACAO"):aba.index('Abas.registrar("antecipacao"')]
    checar("api(" not in bloco and "fetch(" not in bloco and "api(" not in tour
           and "fetch(" not in tour, "o tour nao pode chamar a API")
    # Texto do usuario nunca entra sem escape no aviso.
    checar(tour.count("${esc(") >= 5 and "innerHTML" in tour, "aviso com esc()")

    # Cada alvo (#id) e cada subtela citados nos passos existem na tela.
    alvos = set(re.findall(r'"(#[a-z0-9-]+)', bloco))
    checar(len(alvos) >= 10, alvos)
    for alvo in sorted(alvos):
        checar(f'id="{alvo[1:]}"' in aba or f'id="{alvo[1:]}"' in index,
               f"o alvo {alvo} do tour nao existe na tela")
    subtelas = set(re.findall(r'_subtelaAntecipacao\("([a-z]+)"\)', bloco))
    checar(subtelas == {"notas", "importar", "totais", "calculadora", "tabela"}, subtelas)
    for nome in subtelas:
        checar(f'data-sub="{nome}"' in aba and f'id="ant-sub-{nome}"' in aba,
               f"subtela {nome} do tour nao existe")
    checar('data-aba="antecipacao"' in index, "botao da aba no menu")

    node = shutil.which("node")
    if not node:
        print("PULADO - tour UI: Node não instalado")
        return 0
    script = r'''
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const abertas = [], guardado = new Map();
let falharArmazenamento = false;
const ctx = {console,
  Sessao: {usuario: {usuario: 'carol'}, pode: () => true},
  Abas: {registrar() {}, permitida: (nome) => ctx.liberadas.has(nome), abrir(nome) { abertas.push(nome); }},
  esc: (v) => String(v).replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';'),
  localStorage: {
    getItem(k) { if (falharArmazenamento) throw new Error('bloqueado'); return guardado.has(k) ? guardado.get(k) : null; },
    setItem(k, v) { if (falharArmazenamento) throw new Error('bloqueado'); guardado.set(k, String(v)); }},
  document: {querySelector: () => null, activeElement: null},
  liberadas: new Set(['antecipacao'])};
vm.createContext(ctx);
for (const arquivo of ['tour.js', 'antecipacao.js']) vm.runInContext(fs.readFileSync('webui/' + arquivo, 'utf8'), ctx);
const run = (codigo) => vm.runInContext(codigo, ctx);

// Quem ve o aviso: tem a aba e ainda nao dispensou.
assert.strictEqual(run('Novidades.pendentes().length'), 1);
assert.strictEqual(run('Novidades.pendentes()[0].id'), 'antecipacao.v1');
ctx.liberadas = new Set();
assert.strictEqual(run('Novidades.pendentes().length'), 0, 'sem a aba, sem aviso');
ctx.liberadas = new Set(['antecipacao']);

// A dispensa e' por usuario.
assert.strictEqual(run('Novidades.chave("antecipacao.v1")'), 'novidade:antecipacao.v1:carol');
run('Novidades.dispensar("antecipacao.v1")');
assert.strictEqual(guardado.get('novidade:antecipacao.v1:carol'), '1');
assert.strictEqual(run('Novidades.pendentes().length'), 0, 'dispensado nao volta');
ctx.Sessao.usuario = {usuario: 'bruno'};
assert.strictEqual(run('Novidades.pendentes().length'), 1, 'outro usuario ainda ve');
ctx.Sessao.usuario = {usuario: 'carol'};

// Navegador sem armazenamento: nada quebra e o aviso continua aparecendo.
guardado.clear(); falharArmazenamento = true;
assert.strictEqual(run('Novidades.dispensada("antecipacao.v1")'), false);
run('Novidades.dispensar("antecipacao.v1")');
assert.strictEqual(run('Novidades.pendentes().length'), 1);
falharArmazenamento = false;
delete ctx.localStorage;
assert.strictEqual(run('Novidades.pendentes().length'), 1, 'sem localStorage');
run('Novidades.dispensar("antecipacao.v1")');
ctx.localStorage = {getItem: (k) => guardado.get(k) || null, setItem: (k, v) => guardado.set(k, String(v))};

// O aviso desenhado: titulo, texto escapado e os tres botoes.
const caixa = {innerHTML: 'x', querySelectorAll: () => []};
ctx.caixa = caixa;
assert.strictEqual(run('Novidades.montar(caixa)'), 1);
for (const trecho of ['Antecipação ICMS-BA', 'data-acao="tour"', 'data-acao="abrir"', 'data-acao="dispensar"', 'Ferramenta 11'])
  assert.ok(caixa.innerHTML.includes(trecho), trecho);
assert.strictEqual(run('Novidades.montar(null)'), 0);
run('Novidades.lista.push({id: "x.v1", aba: "antecipacao", selo: "<b>", titulo: "<img src=x>", texto: "a&b", tour() {}})');
run('Novidades.montar(caixa)');
assert.ok(!caixa.innerHTML.includes('<img') && !caixa.innerHTML.includes('<b>'), 'texto escapado');
run('Novidades.lista.pop()');
run('Novidades.dispensar("antecipacao.v1")');
assert.strictEqual(run('Novidades.montar(caixa)'), 0);
assert.strictEqual(caixa.innerHTML, '', 'dispensado: nada desenhado');
guardado.clear();

// Posicao da caixa do tour.
const janela = {largura: 1000, altura: 700}, tam = {largura: 400, altura: 200};
const pos = (alvo) => JSON.parse(run('JSON.stringify(Tour.posicao(' + JSON.stringify(alvo) + ',' + JSON.stringify(tam) + ',' + JSON.stringify(janela) + '))'));
assert.deepStrictEqual(pos({top: 100, bottom: 150, left: 50, right: 300}), {lado: 'abaixo', top: 162, left: 50});
assert.deepStrictEqual(pos({top: 500, bottom: 560, left: 50, right: 300}), {lado: 'acima', top: 288, left: 50});
assert.deepStrictEqual(pos({top: 100, bottom: 600, left: 50, right: 300}), {lado: 'sobre', top: 488, left: 50});
assert.deepStrictEqual(pos(null), {lado: 'centro', top: 250, left: 300});
assert.strictEqual(pos({top: 100, bottom: 150, left: 900, right: 990}).left, 588, 'nao sai pela direita');
assert.strictEqual(pos({top: 100, bottom: 150, left: -40, right: 90}).left, 12, 'nao sai pela esquerda');
// Tela estreita: a caixa mais larga que a janela fica colada na margem.
const estreita = JSON.parse(run('JSON.stringify(Tour.posicao({top:10,bottom:40,left:5,right:300},{largura:380,altura:180},{largura:360,altura:640}))'));
assert.strictEqual(estreita.left, 12);

// Os passos.
const passos = run('TOUR_ANTECIPACAO');
assert.strictEqual(passos.length, 10);
for (const p of passos) {
  assert.ok(p.titulo && p.texto && p.texto.length > 40, 'passo com titulo e texto: ' + p.titulo);
  assert.ok(Array.isArray(p.alvo) && p.alvo.length >= 1, 'passo com alvo: ' + p.titulo);
  assert.strictEqual(typeof p.antes, 'function');
  p.antes();   // sem a tela montada, nao pode quebrar
}

// Sem permissao o tour nao abre a aba; com permissao abre e comeca do passo 1.
let iniciado = null;
run('Tour.iniciar = (passos, opcoes) => { globalThis.__tour = {passos, opcoes}; }');
ctx.liberadas = new Set();
run('iniciarTourAntecipacao()');
assert.deepStrictEqual(abertas, []);
assert.strictEqual(run('typeof globalThis.__tour'), 'undefined');
ctx.liberadas = new Set(['antecipacao']);
run('iniciarTourAntecipacao()');
assert.deepStrictEqual(abertas, ['antecipacao']);
assert.strictEqual(run('globalThis.__tour.passos === TOUR_ANTECIPACAO'), true);
// Concluir o tour dispensa o aviso; so abrir, nao.
assert.strictEqual(run('Novidades.pendentes().length'), 1, 'abrir o tour nao dispensa');
run('globalThis.__tour.opcoes.aoConcluir()');
assert.strictEqual(run('Novidades.pendentes().length'), 0, 'concluir dispensa');
console.log('OK');
'''
    res = subprocess.run([node, "-e", script], cwd=raiz, text=True,
                         capture_output=True, encoding="utf-8", errors="replace")
    checar(res.returncode == 0 and res.stdout.strip().endswith("OK"),
           (res.stderr or res.stdout)[-900:])
    print("OK - tour UI: aviso por usuario, posicao da caixa, passos e ordem dos scripts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
