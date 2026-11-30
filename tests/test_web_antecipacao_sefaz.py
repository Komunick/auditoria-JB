"""Versao web — busca da NF-e na SEFAZ pela chave (spec 029).

A SEFAZ e' FALSA (fixtures/nfe/sefaz_dfe_falsa.py), em 127.0.0.1, com mTLS.
Confere: desligada por padrao, portao de acesso, certificado recusado antes de
conectar, cada resultado por chave, importacao igual a do XML enviado, limite
por hora, bloqueio depois do 656, parada na falha de rede e que senha e
certificado nao ficam em lugar nenhum.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

_TMP = tempfile.mkdtemp(prefix="auditoria_web_antecipacao_sefaz_")
os.environ["AUDITORIA_WEB_DADOS"] = _TMP
VARIAVEIS = ("AUDITORIA_NFE_DFE_AMBIENTE", "AUDITORIA_NFE_DFE_URL",
             "AUDITORIA_NFE_DFE_CA_EXTRA", "AUDITORIA_NFE_DFE_TIMEOUT")
for _nome in VARIAVEIS:
    os.environ.pop(_nome, None)

from fastapi.testclient import TestClient  # noqa: E402

from auditoria_fiscal.core import antecipacao_ba as ab  # noqa: E402
from auditoria_fiscal.web.servidor import criar_app  # noqa: E402
from fixtures.nfe.sefaz_dfe_falsa import SefazDfeFalsa  # noqa: E402
from fixtures.nfse import certificados as cf  # noqa: E402

import nfe_sintetica as fab  # noqa: E402

API = "/api/antecipacao"
ADMIN = {"usuario": "weslley", "nome": "Weslley", "senha": "segredo1"}
ANA = {"usuario": "ana", "nome": "Ana", "senha": "segredo2"}      # busca e importa
BIA = {"usuario": "bia", "nome": "Bia", "senha": "segredo3"}      # busca, nao importa
CAIO = {"usuario": "caio", "nome": "Caio", "senha": "segredo4"}   # importa, nao busca
FILIAL_BLOQUEIO = "11222333000262"
FILIAL_LIMITE = "11222333000343"
METODO = ab.METODO_DIFERENCA_ALIQUOTAS


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def entrar(app, credenciais: dict) -> TestClient:
    cliente = TestClient(app)
    r = cliente.post("/api/login", json={"usuario": credenciais["usuario"],
                                         "senha": credenciais["senha"]})
    checar(r.status_code == 200, f"login {credenciais['usuario']}: {r.text}")
    return cliente


def buscar(cliente, chaves, *, pfx: bytes, senha: str = cf.SENHA, **campos):
    return cliente.post(
        f"{API}/chaves/buscar",
        data={"chaves": "\n".join(chaves), "senha": senha, "metodo": METODO,
              "finalidade": ab.FINALIDADE_REVENDA, "presuncao": "1", **campos},
        files={"certificado": ("empresa.pfx", pfx, "application/x-pkcs12")})


def por_chave(resposta) -> dict[str, dict]:
    """Primeira linha de cada chave (a repetida vem depois)."""
    linhas: dict[str, dict] = {}
    for linha in resposta.json()["itens"]:
        linhas.setdefault(linha["chave"], linha)
    return linhas


def consultas_gravadas() -> list[dict]:
    conn = sqlite3.connect(os.path.join(_TMP, "antecipacao.db"))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(l) for l in conn.execute(
            "SELECT cnpj, chave, ambiente, situacao, c_stat, usuario_login"
            " FROM consulta_sefaz ORDER BY id")]
    finally:
        conn.close()


def main() -> int:
    kit = cf.montar_kit(os.path.join(_TMP, "..", os.path.basename(_TMP) + "_kit"))
    pfx = kit.pfx()
    falsa = SefazDfeFalsa(kit, limite=1000)
    url = falsa.iniciar()
    try:
        return _cenarios(kit, pfx, falsa, url)
    finally:
        falsa.parar()
        for nome in VARIAVEIS:
            os.environ.pop(nome, None)


def _cenarios(kit, pfx: bytes, falsa: SefazDfeFalsa, url: str) -> int:
    app = criar_app()
    adm = TestClient(app)
    checar(adm.post("/api/bootstrap", json=ADMIN).status_code == 200, "bootstrap")

    usuarios = adm.get("/api/admin/usuarios").json()
    slugs = {i["slug"] for g in usuarios["catalogo"] for i in g["itens"]}
    checar("antecipacao.consultar_sefaz" in slugs, "slug novo no catalogo")
    checar("antecipacao.consultar_sefaz" not in usuarios["padrao_novo"],
           "a permissao nova nao entra no padrao de usuario novo")
    for pessoa, permissoes in (
            (ANA, ["aba.antecipacao", "antecipacao.importar",
                   "antecipacao.consultar_sefaz"]),
            (BIA, ["aba.antecipacao", "antecipacao.consultar_sefaz"]),
            (CAIO, ["aba.antecipacao", "antecipacao.importar"])):
        r = adm.post("/api/admin/usuarios", json={
            **pessoa, "admin": False, "permissoes": permissoes})
        checar(r.status_code == 200, r.text[:160])
    ana, bia, caio = entrar(app, ANA), entrar(app, BIA), entrar(app, CAIO)

    completa = fab.chave("SP", 1)
    falsa.publicar(completa, fab.nota_sp_com_destaque(1), manifestada=True)

    # ------------------------------------------------------------------
    # CA-10: desligada por padrao. Nada sai e a tela nao oferece a busca.

    sefaz = ana.get(f"{API}/catalogo").json()["sefaz"]
    checar(sefaz == {"disponivel": False, "chaves_por_pedido": 20,
                     "limite_por_hora": 20}, sefaz)
    r = buscar(ana, [completa], pfx=pfx)
    checar(r.status_code == 409
           and r.json()["detail"]["code"] == "CONSULTA_SEFAZ_NAO_CONFIGURADA", r.text)
    checar(not falsa.pedidos, "nada pode sair com a busca desligada")

    # Endereco fora dos hosts oficiais: configuracao recusada, nada sai.
    os.environ["AUDITORIA_NFE_DFE_AMBIENTE"] = "producao"
    os.environ["AUDITORIA_NFE_DFE_URL"] = "https://exemplo.com/x.asmx"
    checar(ana.get(f"{API}/catalogo").json()["sefaz"]["disponivel"] is False,
           "configuracao invalida conta como desligada")
    r = buscar(ana, [completa], pfx=pfx)
    checar(r.status_code == 409 and r.json()["detail"]["code"] == "DESTINO_PROIBIDO", r.text)

    os.environ["AUDITORIA_NFE_DFE_AMBIENTE"] = "homologacao"
    os.environ["AUDITORIA_NFE_DFE_URL"] = url
    os.environ["AUDITORIA_NFE_DFE_CA_EXTRA"] = kit.ca_pem
    os.environ["AUDITORIA_NFE_DFE_TIMEOUT"] = "2"
    sefaz = ana.get(f"{API}/catalogo").json()["sefaz"]
    checar(sefaz["disponivel"] and sefaz["rotulo"] == "Homologação"
           and sefaz["host"] == "127.0.0.1", sefaz)

    # ------------------------------------------------------------------
    # CA-11: portao de acesso.

    checar(buscar(TestClient(app), [completa], pfx=pfx).status_code == 401,
           "sem login")
    r = buscar(caio, [completa], pfx=pfx)
    checar(r.status_code == 403, f"sem a permissao de buscar: {r.status_code}")
    r = buscar(bia, [completa], pfx=pfx)
    checar(r.status_code == 403 and "importar" in r.json()["detail"]["detail"], r.text)
    historico = adm.get("/api/admin/historico", params={"limite": 300}).json()["itens"]
    negados = [e for e in historico if e["acao"] == "antecipacao.consultar_sefaz"
               and e["resultado"] == "negado"]
    checar({e["usuario"] for e in negados} >= {"caio", "bia"},
           f"as tentativas negadas deveriam estar na trilha: {negados}")
    checar(not falsa.pedidos, "acesso negado nao consulta a SEFAZ")

    # ------------------------------------------------------------------
    # CA-09: certificado e pedido recusados antes de qualquer conexao.

    for resposta, codigo in (
            (buscar(ana, [completa], pfx=pfx, senha="errada"), "CERTIFICADO_RECUSADO"),
            (buscar(ana, [completa], pfx=b"nao e certificado"), "CERTIFICADO_RECUSADO"),
            (buscar(ana, [completa], pfx=pfx, cnpj=cf.OUTRO_CNPJ),
             "CNPJ_DE_OUTRA_EMPRESA"),
            (buscar(ana, [], pfx=pfx), "SEM_CHAVES"),
            (buscar(ana, [fab.chave("SP", 300 + i) for i in range(21)], pfx=pfx),
             "CHAVES_DEMAIS"),
            (buscar(ana, [completa], pfx=pfx, metodo="inventado"), None)):
        checar(resposta.status_code == 422, resposta.text[:200])
        if codigo:
            checar(resposta.json()["detail"]["code"] == codigo, resposta.text[:200])
    vencido = cf.pfx(cf.gerar_ecnpj(
        kit.ac, de=cf._AGORA - cf.dt.timedelta(days=30),
        ate=cf._AGORA - cf.dt.timedelta(days=1)), ac=kit.ac)
    r = buscar(ana, [completa], pfx=vencido)
    checar(r.status_code == 422 and "venceu" in r.json()["detail"]["detail"], r.text)
    checar(not falsa.pedidos, "certificado recusado nao consulta a SEFAZ")

    # ------------------------------------------------------------------
    # Fluxo principal: uma chave de cada tipo no mesmo pedido.

    so_resumo = fab.chave("GO", 2)
    falsa.publicar(so_resumo, fab.nota_go_sem_destaque(2), manifestada=False)
    ausente = fab.chave("SP", 77)
    ja_importada = fab.chave("SP", 3)
    r = ana.post(f"{API}/importar", data={"metodo": METODO, "presuncao": "1"},
                 files=[("arquivos", ("n3.xml", fab.nota_importado_sem_destaque(3),
                                      "text/xml"))])
    checar(r.status_code == 200 and r.json()["contagem"] == {"importada": 1}, r.text)
    da_bahia = fab.chave("BA", 5)
    modelo_65 = fab.chave("SP", 6, modelo="65")
    invalida = completa[:43] + ("0" if completa[43] != "0" else "1")

    r = buscar(ana, [completa, so_resumo, ausente, ja_importada, da_bahia,
                     modelo_65, invalida, completa], pfx=pfx)
    checar(r.status_code == 200, r.text[:300])
    corpo = r.json()
    linhas = por_chave(r)
    checar(corpo["contagem"] == {"importada": 1, "resumo": 1, "nao_localizada": 1,
                                 "duplicada": 1, "fora_do_escopo": 2,
                                 "invalida": 1, "repetida": 1}, corpo["contagem"])

    # CA-02: a nota completa entra como no envio do XML.
    nota = linhas[completa]
    checar(nota["situacao"] == "importada" and nota["itens"] == 1
           and nota["a_recolher"]["centavos"] == 15792 and nota["c_stat"] == "138",
           nota)
    # CA-03: resumo e 137 nao gravam nota e explicam o motivo.
    resumo = linhas[so_resumo]
    checar(resumo["situacao"] == "resumo" and "manifestação" in resumo["mensagem"]
           and resumo["resumo"]["nome_emitente"] == "FORNECEDOR FICTICIO SA"
           and resumo.get("nota_id") is None, resumo)
    checar(linhas[ausente]["situacao"] == "nao_localizada"
           and linhas[ausente]["c_stat"] == "137", linhas[ausente])
    # CA-04: o que nao precisa de consulta nao gasta consulta.
    checar(linhas[ja_importada]["situacao"] == "duplicada"
           and "Nada foi consultado" in linhas[ja_importada]["mensagem"],
           linhas[ja_importada])
    checar(linhas[da_bahia]["situacao"] == "fora_do_escopo"
           and linhas[modelo_65]["situacao"] == "fora_do_escopo", "fora do escopo")
    checar(linhas[invalida]["situacao"] == "invalida", linhas[invalida])
    checar([p["chave"] for p in falsa.pedidos] == [completa, so_resumo, ausente],
           f"so tres chaves deveriam ir a SEFAZ: {[p['chave'] for p in falsa.pedidos]}")
    checar(all(p["valido"] and p["cnpj"] == cf.CNPJ for p in falsa.pedidos),
           "pedidos no leiaute da NT, com o CNPJ do certificado")
    checar(set(falsa.cnpjs_conexao) == {cf.CNPJ}, "mTLS com o certificado enviado")
    checar(corpo["consultas"] == 3 and corpo["cota"]["restantes"] == 17
           and corpo["cnpj"] == cf.CNPJ and corpo["ambiente"] == "homologacao",
           corpo)
    checar(corpo["certificado"]["titular"] == "ESCOLA EXEMPLO LTDA", corpo)

    notas = ana.get(f"{API}/notas").json()
    checar(notas["total"] == 2, f"so a completa e a enviada a mao: {notas['total']}")
    # O XML guardado e' o que veio da SEFAZ, byte a byte.
    sha = hashlib.sha256(fab.nota_sp_com_destaque(1)).hexdigest()
    guardado = os.path.join(_TMP, "antecipacao", "origens", f"{sha}.xml")
    checar(os.path.isfile(guardado), "XML da SEFAZ guardado")
    with open(guardado, "rb") as arq:
        checar(arq.read() == fab.nota_sp_com_destaque(1), "XML igual ao da SEFAZ")
    checar(len(os.listdir(os.path.dirname(guardado))) == 2,
           "resumo e 137 nao deixam arquivo")

    # Mesma nota por XML e pela SEFAZ: mesma memoria de calculo.
    falsa.publicar(fab.chave("SP", 12), fab.nota_sp_com_destaque(12), manifestada=True)
    r = buscar(ana, [fab.chave("SP", 12)], pfx=pfx)
    pela_sefaz = por_chave(r)[fab.chave("SP", 12)]
    r = ana.post(f"{API}/importar", data={
        "metodo": METODO, "finalidade": ab.FINALIDADE_REVENDA, "presuncao": "1"},
                 files=[("arquivos", ("n11.xml", fab.nota_sp_com_destaque(11),
                                      "text/xml"))])
    a_mao = r.json()["itens"][0]
    d1 = ana.get(f"{API}/notas/{pela_sefaz['nota_id']}").json()
    d2 = ana.get(f"{API}/notas/{a_mao['nota_id']}").json()
    checar(d1["estado"] == d2["estado"] == "em_revisao"
           and d1["metodo"] == d2["metodo"] == METODO and d1["tem_xml"]
           and d1["lista_itens"][0]["memoria"] == d2["lista_itens"][0]["memoria"]
           and d1["lista_itens"][0]["a_recolher"] == d2["lista_itens"][0]["a_recolher"]
           and d1["lista_itens"][0]["decisao"] == d2["lista_itens"][0]["decisao"],
           "nota buscada na SEFAZ deveria ficar igual a nota enviada por XML")

    # Buscar de novo o que ja entrou nao gasta consulta.
    antes = len(falsa.pedidos)
    r = buscar(ana, [completa], pfx=pfx)
    checar(por_chave(r)[completa]["situacao"] == "duplicada"
           and len(falsa.pedidos) == antes and r.json()["consultas"] == 0, r.text)

    # Trilha das consultas e trilha de uso.
    gravadas = consultas_gravadas()
    checar([(g["chave"], g["situacao"], g["c_stat"]) for g in gravadas[:3]]
           == [(completa, "completa", "138"), (so_resumo, "resumo", "138"),
               (ausente, "nao_localizada", "137")], gravadas[:3])
    checar(all(g["cnpj"] == cf.CNPJ and g["ambiente"] == "homologacao"
               and g["usuario_login"] == "ana" for g in gravadas), gravadas)
    historico = adm.get("/api/admin/historico", params={"limite": 300}).json()["itens"]
    feitos = [e for e in historico if e["acao"] == "antecipacao.consultar_sefaz"
              and e["resultado"] == "ok"]
    checar(feitos and any("3 consulta(s)" in e["detalhe"] and cf.CNPJ in e["detalhe"]
                          for e in feitos), feitos[:2])

    # ------------------------------------------------------------------
    # CA-05: nota de outra chave nao entra.

    alvo, outra = fab.chave("SP", 20), fab.chave("SP", 21)
    falsa.publicar(alvo, fab.nota_sp_com_destaque(20), manifestada=True)
    falsa.publicar(outra, fab.nota_sp_com_destaque(21), manifestada=True)
    falsa.programar("chave_trocada")
    r = buscar(ana, [alvo], pfx=pfx)
    linha = por_chave(r)[alvo]
    checar(linha["situacao"] == "resposta_invalida" and "diferente" in linha["mensagem"],
           linha)
    existentes = {n["chave"] for n in ana.get(f"{API}/notas").json()["itens"]}
    checar(alvo not in existentes and outra not in existentes,
           "nota de chave trocada nao pode ser importada")

    # Rejeicao da SEFAZ: codigo, texto e significado na tela.
    falsa.programar("653")
    r = buscar(ana, [alvo], pfx=pfx)
    linha = por_chave(r)[alvo]
    checar(linha["situacao"] == "rejeitada" and linha["c_stat"] == "653"
           and "cancelada" in linha["mensagem"] and linha["motivo_sefaz"], linha)

    # Nota completa fora do escopo (destino fora da BA): recusada, sem arquivo.
    de_fora = fab.chave("SP", 30)
    falsa.publicar(de_fora, fab.nota_sp_com_destaque(30, uf_dest="PE"),
                   manifestada=True)
    r = buscar(ana, [de_fora], pfx=pfx)
    linha = por_chave(r)[de_fora]
    checar(linha["situacao"] == "recusada" and linha["mensagem"], linha)
    sha = hashlib.sha256(fab.nota_sp_com_destaque(30, uf_dest="PE")).hexdigest()
    checar(not os.path.exists(os.path.join(_TMP, "antecipacao", "origens",
                                           f"{sha}.xml")), "recusada nao guarda XML")

    # ------------------------------------------------------------------
    # CA-08: falha de comunicacao para o lote.

    antes = len(falsa.pedidos)
    falsa.programar("http_500")
    tres = [fab.chave("SP", 40), fab.chave("SP", 41), fab.chave("SP", 42)]
    r = buscar(ana, tres, pfx=pfx)
    linhas = por_chave(r)
    checar([linhas[c]["situacao"] for c in tres]
           == ["sem_resposta", "nao_consultada", "nao_consultada"],
           [linhas[c]["situacao"] for c in tres])
    checar(len(falsa.pedidos) == antes + 1 and r.json()["consultas"] == 1,
           "depois da falha, nada mais sai")

    # ------------------------------------------------------------------
    # CA-07: 656 para o lote e o CNPJ fica uma hora sem consultar.

    antes = len(falsa.pedidos)
    falsa.programar("656")
    duas = [fab.chave("SP", 50), fab.chave("SP", 51)]
    r = buscar(ana, duas, pfx=pfx, cnpj=FILIAL_BLOQUEIO)
    linhas = por_chave(r)
    checar(linhas[duas[0]]["situacao"] == "bloqueada"
           and linhas[duas[0]]["c_stat"] == "656"
           and linhas[duas[1]]["situacao"] == "nao_consultada", linhas)
    checar(len(falsa.pedidos) == antes + 1, "so a primeira saiu")
    checar(falsa.pedidos[-1]["cnpj"] == FILIAL_BLOQUEIO, "CNPJ da filial no pedido")
    r = buscar(ana, [fab.chave("SP", 52), fab.chave("SP", 53)], pfx=pfx,
               cnpj=FILIAL_BLOQUEIO)
    corpo = r.json()
    checar([l["situacao"] for l in corpo["itens"]] == ["bloqueada", "nao_consultada"]
           and corpo["consultas"] == 0 and corpo["cota"]["bloqueado_ate"]
           and len(falsa.pedidos) == antes + 1,
           f"bloqueado: nada pode sair por uma hora: {corpo}")
    # O bloqueio e' do CNPJ consultado: o da matriz continua livre.
    r = buscar(ana, [fab.chave("SP", 54)], pfx=pfx)
    checar(por_chave(r)[fab.chave("SP", 54)]["situacao"] == "nao_localizada", r.text)

    # ------------------------------------------------------------------
    # CA-06: a 21a consulta do CNPJ na mesma hora nao sai daqui.

    antes = len(falsa.pedidos)
    vinte = [fab.chave("SP", 100 + i) for i in range(20)]
    r = buscar(ana, vinte, pfx=pfx, cnpj=FILIAL_LIMITE)
    corpo = r.json()
    checar(corpo["contagem"] == {"nao_localizada": 20} and corpo["consultas"] == 20
           and corpo["cota"]["restantes"] == 0, corpo["contagem"])
    checar(len(falsa.pedidos) == antes + 20, "as vinte sairam")
    r = buscar(ana, [fab.chave("SP", 130), fab.chave("SP", 131)], pfx=pfx,
               cnpj=FILIAL_LIMITE)
    corpo = r.json()
    checar([l["situacao"] for l in corpo["itens"]] == ["bloqueada", "nao_consultada"]
           and "20 por hora" in corpo["itens"][0]["mensagem"]
           and corpo["consultas"] == 0 and len(falsa.pedidos) == antes + 20,
           f"a 21a nao pode sair: {corpo}")

    # ------------------------------------------------------------------
    # CA-12: senha e certificado nao ficam em lugar nenhum.

    respostas = adm.get("/api/admin/historico", params={"limite": 500}).text
    checar(cf.SENHA not in respostas, "senha na trilha de uso")
    achados = []
    for pasta, _, arquivos in os.walk(_TMP):
        for nome in arquivos:
            with open(os.path.join(pasta, nome), "rb") as arq:
                dado = arq.read()
            if cf.SENHA.encode() in dado or pfx[:48] in dado or b"PRIVATE KEY" in dado:
                achados.append(nome)
    checar(not achados, f"senha, certificado ou chave em disco: {achados}")
    sobras = [n for n in os.listdir(tempfile.gettempdir()) if n.startswith("nfse_tls_")]
    checar(not sobras, f"pasta temporaria da chave ficou: {sobras}")

    # A tela existe.
    js = adm.get("/antecipacao.js").text
    checar('id="ant-buscar-sefaz"' in js and "/api/antecipacao/chaves/buscar" in js
           and 'Sessao.pode("antecipacao.consultar_sefaz")' in js,
           "a busca deveria estar na tela")

    print("OK - web antecipacao sefaz: acesso, certificado, resultados, limites e sigilo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
