"""Consulta de NF-e pela chave no Ambiente Nacional (spec 029).

Parte pura (pedido e leitura da resposta, pela NT 2014.002) e o cliente mTLS
contra a SEFAZ FALSA (fixtures/nfe/sefaz_dfe_falsa.py), em 127.0.0.1. Nada
sai para a SEFAZ de verdade.
"""

from __future__ import annotations

import base64
import datetime as dt
import gzip
import os
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from lxml import etree  # noqa: E402

from auditoria_fiscal.core import nfe_distribuicao as nd  # noqa: E402
from auditoria_fiscal.ferramentas import nfe_dfe  # noqa: E402
from fixtures.nfe.sefaz_dfe_falsa import SefazDfeFalsa, resumo_nfe  # noqa: E402
from fixtures.nfse import certificados as cf  # noqa: E402

import nfe_sintetica as fab  # noqa: E402

AGORA = dt.datetime.now(dt.timezone.utc)
VARIAVEIS = ("AUDITORIA_NFE_DFE_AMBIENTE", "AUDITORIA_NFE_DFE_URL",
             "AUDITORIA_NFE_DFE_CA_EXTRA", "AUDITORIA_NFE_DFE_TIMEOUT")


def checar(cond, msg):
    if not cond:
        print(f"FALHOU - {msg}")
        raise SystemExit(1)


def codigo(funcao, *args, **kwargs) -> str | None:
    try:
        funcao(*args, **kwargs)
    except (nfe_dfe.ErroConsulta, nd.ErroDistribuicao) as exc:
        return exc.codigo
    return None


def resposta(c_stat: str, documentos=(), motivo: str = "motivo") -> bytes:
    lote = ""
    if documentos:
        lote = "<loteDistDFeInt>" + "".join(
            f'<docZip NSU="1" schema="{esquema}">'
            f"{base64.b64encode(gzip.compress(xml)).decode()}</docZip>"
            for esquema, xml in documentos) + "</loteDistDFeInt>"
    return (f'<soap:Envelope xmlns:soap="{nd.NS_SOAP}"><soap:Body>'
            f'<nfeDistDFeInteresseResponse xmlns="{nd.NS_WSDL}">'
            f'<nfeDistDFeInteresseResult><retDistDFeInt xmlns="{nd.NS_NFE}" '
            f'versao="1.01"><tpAmb>1</tpAmb><cStat>{c_stat}</cStat>'
            f"<xMotivo>{motivo}</xMotivo>{lote}</retDistDFeInt>"
            "</nfeDistDFeInteresseResult></nfeDistDFeInteresseResponse>"
            "</soap:Body></soap:Envelope>").encode()


def parte_pura() -> None:
    chave = fab.chave("SP", 1)
    outra = fab.chave("SP", 2)

    # CA-01: o pedido segue o leiaute da NT (ordem, versao, sem prefixo).
    pedido = nd.montar_pedido(chave, fab.CNPJ_DEST, "producao")
    raiz = etree.fromstring(pedido)
    dist = raiz.find(f"{{{nd.NS_SOAP}}}Body/{{{nd.NS_WSDL}}}nfeDistDFeInteresse/"
                     f"{{{nd.NS_WSDL}}}nfeDadosMsg/{{{nd.NS_NFE}}}distDFeInt")
    checar(dist is not None and dist.get("versao") == "1.01", "distDFeInt 1.01")
    checar([etree.QName(f).localname for f in dist]
           == ["tpAmb", "cUFAutor", "CNPJ", "consChNFe"], "ordem dos campos")
    checar(dist.findtext(f"{{{nd.NS_NFE}}}tpAmb") == "1"
           and dist.findtext(f"{{{nd.NS_NFE}}}cUFAutor") == "29"
           and dist.findtext(f"{{{nd.NS_NFE}}}CNPJ") == fab.CNPJ_DEST
           and dist.findtext(f"{{{nd.NS_NFE}}}consChNFe/{{{nd.NS_NFE}}}chNFe")
           == chave, "conteudo do pedido")
    checar(b"<distDFeInt " in pedido and b"<ns" not in pedido,
           "sem prefixo de namespace no leiaute (rejeicao 404)")
    homolog = nd.montar_pedido(chave, fab.CNPJ_DEST, "homologacao")
    checar(b"<tpAmb>2</tpAmb>" in homolog, "homologacao = tpAmb 2")
    for args in ((chave[:43], fab.CNPJ_DEST, "producao"),
                 (chave, "123", "producao"), (chave, fab.CNPJ_DEST, "teste")):
        checar(codigo(nd.montar_pedido, *args) == nd.PEDIDO_INVALIDO, args)
    # Texto hostil nao entra no XML: so digitos passam.
    checar(codigo(nd.montar_pedido, chave[:40] + "<x/>", fab.CNPJ_DEST,
                  "producao") == nd.PEDIDO_INVALIDO, "chave com marcacao")

    # 138 com a nota completa da chave pedida.
    nota = fab.nota_sp_com_destaque()
    r = nd.ler_resposta(resposta("138", [("procNFe_v4.00.xsd", nota)]), chave)
    checar(r.situacao == nd.COMPLETA and r.xml == nota and r.c_stat == "138", r)
    # CA-05: nota de outra chave nao e' aceita.
    r = nd.ler_resposta(resposta("138", [("procNFe_v4.00.xsd", nota)]), outra)
    checar(r.situacao == nd.RESPOSTA_INVALIDA and r.xml is None, r)
    # 138 so com o resumo: sem manifestacao.
    r = nd.ler_resposta(resposta("138", [("resNFe_v1.01.xsd", resumo_nfe(chave))]),
                        chave)
    checar(r.situacao == nd.RESUMO and r.xml is None
           and r.resumo["nome_emitente"] == "FORNECEDOR FICTICIO SA"
           and r.resumo["valor"] == "1000.00" and r.resumo["emissao"] == "2026-10-05"
           and r.resumo["situacao"] == "Uso autorizado"
           and "manifestação" in r.mensagem, r)
    # Resumo de outra chave nao serve.
    r = nd.ler_resposta(resposta("138", [("resNFe_v1.01.xsd", resumo_nfe(outra))]),
                        chave)
    checar(r.situacao == nd.RESPOSTA_INVALIDA, r)
    # Evento no lugar da nota: nada util.
    r = nd.ler_resposta(resposta("138", [("resEvento_v1.01.xsd", b"<a/>")]), chave)
    checar(r.situacao == nd.RESPOSTA_INVALIDA, r)

    # Codigos de resultado.
    for c_stat, esperado in (("137", nd.NAO_LOCALIZADA), ("656", nd.CONSUMO_INDEVIDO),
                             ("108", nd.INDISPONIVEL), ("109", nd.INDISPONIVEL),
                             ("632", nd.REJEITADA), ("640", nd.REJEITADA),
                             ("653", nd.REJEITADA), ("593", nd.REJEITADA),
                             ("999", nd.REJEITADA)):
        r = nd.ler_resposta(resposta(c_stat, motivo="Rejeicao: x"), chave)
        checar(r.situacao == esperado and r.c_stat == c_stat and r.mensagem
               and r.motivo == "Rejeicao: x", (c_stat, r))
    checar("90 dias" in nd.ler_resposta(resposta("632"), chave).mensagem, "632")
    checar("cancelada" in nd.ler_resposta(resposta("653"), chave).mensagem, "653")

    # Respostas estranhas nunca levantam.
    for corpo in (b"", b"nao e xml", b"<a/>", resposta("abc"), resposta("138"),
                  resposta("138", [("procNFe_v4.00.xsd", b"<quebrado")])):
        r = nd.ler_resposta(corpo, chave)
        checar(r.situacao == nd.RESPOSTA_INVALIDA and r.xml is None, corpo[:30])
    # docZip que nao e' gzip.
    lixo = resposta("138").replace(
        b"</retDistDFeInt>",
        b'<loteDistDFeInt><docZip NSU="1" schema="procNFe_v4.00.xsd">QUJD'
        b"</docZip></loteDistDFeInt></retDistDFeInt>")
    checar(nd.ler_resposta(lixo, chave).situacao == nd.RESPOSTA_INVALIDA, "gzip")
    # Bomba de descompressao: para no teto.
    bomba = resposta("138", [("procNFe_v4.00.xsd", b"0" * (nd.MAX_XML + 10))])
    checar(nd.ler_resposta(bomba, chave).situacao == nd.RESPOSTA_INVALIDA, "teto")
    # Entidade externa nao e' resolvida.
    xxe = (b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x SYSTEM "file:///c:/x">]>'
           b"<a>&x;</a>")
    checar(nd.ler_resposta(xxe, chave).situacao == nd.RESPOSTA_INVALIDA, "xxe")

    checar(nd.chave_do_documento(nota) == chave, "chave do procNFe")
    checar(nd.chave_do_documento(b"<a/>") == "", "sem infNFe")
    checar(nd.LIMITE_POR_HORA == 20, "limite da NT")

    # Limite arquitetural: o nucleo nao conhece rede, banco nem web.
    with open(os.path.join(RAIZ, "src", "auditoria_fiscal", "core",
                           "nfe_distribuicao.py"), encoding="utf-8") as arq:
        fonte = arq.read()
    for proibido in ("fastapi", "starlette", "sqlite3", "http.client",
                     "import ssl", "import socket", "requests", "from ..web",
                     "from ..ferramentas"):
        checar(proibido not in fonte, f"nucleo nao pode usar {proibido}")


def certificado_e_ambiente(kit) -> None:
    # CA-09: certificado recusado antes de qualquer conexao.
    cert = nfe_dfe.abrir_certificado(kit.pfx(), cf.SENHA, AGORA)
    checar(cert.cnpj == cf.CNPJ, cert)
    checar(codigo(nfe_dfe.abrir_certificado, kit.pfx(), "errada", AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "senha errada")
    checar(codigo(nfe_dfe.abrir_certificado, b"", cf.SENHA, AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "sem arquivo")
    checar(codigo(nfe_dfe.abrir_certificado, b"nao e pfx", cf.SENHA, AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "arquivo qualquer")
    vencido = cf.gerar_ecnpj(kit.ac, de=AGORA - dt.timedelta(days=30),
                             ate=AGORA - dt.timedelta(days=1))
    checar(codigo(nfe_dfe.abrir_certificado, cf.pfx(vencido), cf.SENHA, AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "vencido")
    futuro = cf.gerar_ecnpj(kit.ac, de=AGORA + dt.timedelta(days=1))
    checar(codigo(nfe_dfe.abrir_certificado, cf.pfx(futuro), cf.SENHA, AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "ainda nao valido")
    sem_cnpj = cf.gerar_ecnpj(kit.ac, cnpj=None)
    checar(codigo(nfe_dfe.abrir_certificado, cf.pfx(sem_cnpj), cf.SENHA, AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "sem CNPJ")
    de_ac = cf.gerar_ecnpj(kit.ac, eh_ac=True)
    checar(codigo(nfe_dfe.abrir_certificado, cf.pfx(de_ac), cf.SENHA, AGORA)
           == nfe_dfe.CERTIFICADO_RECUSADO, "certificado de AC")
    checar(codigo(nfe_dfe.abrir_certificado, cf.pfx_sem_chave(kit.ecnpj),
                  cf.SENHA, AGORA) == nfe_dfe.CERTIFICADO_RECUSADO, "sem chave")
    # A mensagem de erro nao carrega a senha.
    try:
        nfe_dfe.abrir_certificado(kit.pfx(), "senha-secreta-123", AGORA)
    except nfe_dfe.ErroConsulta as exc:
        checar("senha-secreta-123" not in str(exc), "senha na mensagem")
    checar("chave=<oculta>" in repr(cert) and "PRIVATE" not in repr(cert),
           "a chave nao aparece no repr")

    # CNPJ consultado: o do certificado ou filial do mesmo CNPJ-base.
    checar(nfe_dfe.cnpj_da_consulta(cert) == cf.CNPJ, "padrao")
    checar(nfe_dfe.cnpj_da_consulta(cert, "11.222.333/0002-62")
           == "11222333000262", "filial")
    checar(codigo(nfe_dfe.cnpj_da_consulta, cert, cf.OUTRO_CNPJ)
           == nfe_dfe.CNPJ_DE_OUTRA_EMPRESA, "outro CNPJ-base")
    checar(codigo(nfe_dfe.cnpj_da_consulta, cert, "123")
           == nfe_dfe.CNPJ_DE_OUTRA_EMPRESA, "CNPJ curto")

    # CA-13: destino so o Ambiente Nacional (ou loopback, para os testes).
    for url in ("https://www1.nfe.fazenda.gov.br.exemplo.com/x",
                "http://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/x.asmx",
                "https://exemplo.com/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx",
                "https://nfe.sefaz.ba.gov.br/x", ""):
        checar(codigo(nfe_dfe.conferir_destino, url) == nfe_dfe.DESTINO_PROIBIDO,
               url)
    for url in nfe_dfe.URLS.values():
        checar(nfe_dfe.conferir_destino(url) in nfe_dfe.HOSTS_OFICIAIS, url)
    checar(nfe_dfe.URLS["producao"] == "https://www1.nfe.fazenda.gov.br/"
           "NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx", "endereco de producao")

    # CA-10: desligada por padrao.
    guardadas = {v: os.environ.pop(v, None) for v in VARIAVEIS}
    try:
        checar(nfe_dfe.ambiente_configurado() is None, "desligada sem variavel")
        os.environ["AUDITORIA_NFE_DFE_AMBIENTE"] = "qualquer"
        checar(nfe_dfe.ambiente_configurado() is None, "valor desconhecido")
        os.environ["AUDITORIA_NFE_DFE_AMBIENTE"] = "Producao"
        amb = nfe_dfe.ambiente_configurado()
        checar(amb.nome == "producao" and amb.url == nfe_dfe.URLS["producao"]
               and amb.timeout == 30.0 and amb.ca_extra is None, amb)
        checar(amb.para_tela() == {"ambiente": "producao", "rotulo": "Produção",
                                   "host": "www1.nfe.fazenda.gov.br"}, amb.para_tela())
        os.environ["AUDITORIA_NFE_DFE_AMBIENTE"] = "homologacao"
        checar(nfe_dfe.ambiente_configurado().url == nfe_dfe.URLS["homologacao"],
               "homologacao")
        os.environ["AUDITORIA_NFE_DFE_URL"] = "https://exemplo.com/x"
        checar(codigo(nfe_dfe.ambiente_configurado) == nfe_dfe.DESTINO_PROIBIDO,
               "URL trocada para fora")
        os.environ["AUDITORIA_NFE_DFE_URL"] = "https://127.0.0.1:9/x"
        os.environ["AUDITORIA_NFE_DFE_TIMEOUT"] = "abc"
        checar(nfe_dfe.ambiente_configurado().timeout == 30.0, "timeout invalido")
        os.environ["AUDITORIA_NFE_DFE_TIMEOUT"] = "9999"
        checar(nfe_dfe.ambiente_configurado().timeout == 120.0, "teto do timeout")
    finally:
        for nome, valor in guardadas.items():
            os.environ.pop(nome, None)
            if valor is not None:
                os.environ[nome] = valor


def cliente_contra_a_falsa(kit, pasta: str) -> None:
    falsa = SefazDfeFalsa(kit, atraso=2.5)
    url = falsa.iniciar()
    try:
        cert = nfe_dfe.abrir_certificado(kit.pfx(), cf.SENHA, AGORA)
        ambiente = nfe_dfe.Ambiente("homologacao", url, kit.ca_pem, 1.0)
        cliente = nfe_dfe.ClienteDFe(cert, ambiente)
        completa, resumo, ausente = (fab.chave("SP", 1), fab.chave("GO", 2),
                                     fab.chave("SP", 99))
        falsa.publicar(completa, fab.nota_sp_com_destaque(), manifestada=True)
        falsa.publicar(resumo, fab.nota_go_sem_destaque(), manifestada=False)

        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nd.COMPLETA and r.xml == fab.nota_sp_com_destaque(), r)
        pedido = falsa.pedidos[-1]
        checar(pedido["valido"] and pedido["chave"] == completa
               and pedido["cnpj"] == cf.CNPJ
               and pedido["tipo"].startswith("text/xml"), pedido)
        checar(b"<tpAmb>2</tpAmb>" in pedido["corpo"], "ambiente do pedido")
        checar(falsa.cnpjs_conexao[-1] == cf.CNPJ, "mTLS com o e-CNPJ")

        r = cliente.consultar_chave(resumo, cf.CNPJ)
        checar(r.situacao == nd.RESUMO and r.xml is None and r.resumo["chave"] == resumo, r)
        r = cliente.consultar_chave(ausente, cf.CNPJ)
        checar(r.situacao == nd.NAO_LOCALIZADA and r.c_stat == "137", r)

        # CNPJ de outra empresa no pedido: a SEFAZ rejeita (593).
        r = cliente.consultar_chave(completa, cf.OUTRO_CNPJ)
        checar(r.situacao == nd.REJEITADA and r.c_stat == "593", r)

        falsa.programar("chave_trocada")
        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nd.RESPOSTA_INVALIDA and r.xml is None, r)
        falsa.programar("653")
        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nd.REJEITADA and r.c_stat == "653", r)
        falsa.programar("656")
        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nd.CONSUMO_INDEVIDO and "1 hora" in r.mensagem, r)
        falsa.programar("lixo")
        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nd.RESPOSTA_INVALIDA, r)
        falsa.programar("http_500")
        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nfe_dfe.SEM_RESPOSTA, r)
        falsa.programar("demorar")           # 2,5 s contra 1 s de espera
        r = cliente.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nfe_dfe.SEM_RESPOSTA and "a tempo" in r.mensagem, r)

        # O servidor e' sempre verificado: sem a AC de teste, nada sai.
        desconfiado = nfe_dfe.ClienteDFe(cert, nfe_dfe.Ambiente(
            "homologacao", url, None, 1.0))
        antes = len(falsa.pedidos)
        r = desconfiado.consultar_chave(completa, cf.CNPJ)
        checar(r.situacao == nfe_dfe.SEM_CONEXAO and len(falsa.pedidos) == antes, r)

        # Certificado de outra AC: o servidor recusa na conexao.
        outra_ac = cf.gerar_ac("AC Estranha")
        estranho = nfe_dfe.abrir_certificado(
            cf.pfx(cf.gerar_ecnpj(outra_ac), ac=outra_ac), cf.SENHA, AGORA)
        r = nfe_dfe.ClienteDFe(estranho, ambiente).consultar_chave(completa, cf.CNPJ)
        checar(r.situacao in (nfe_dfe.SEM_CONEXAO, nfe_dfe.SEM_RESPOSTA)
               and len(falsa.pedidos) == antes, r)

        # Destino proibido nem cria o cliente.
        checar(codigo(nfe_dfe.ClienteDFe, cert, nfe_dfe.Ambiente(
            "producao", "https://exemplo.com/x", None, 1.0))
            == nfe_dfe.DESTINO_PROIBIDO, "cliente para fora")

        # A chave privada nao fica em disco depois de montar o contexto.
        sobras = [n for n in os.listdir(tempfile.gettempdir())
                  if n.startswith("nfse_tls_")]
        checar(not sobras, f"pasta temporaria da chave ficou: {sobras}")
    finally:
        falsa.parar()

    # Servidor fora do ar: nada saiu.
    r = cliente.consultar_chave(completa, cf.CNPJ)
    checar(r.situacao == nfe_dfe.SEM_CONEXAO, r)


def main() -> int:
    pasta = tempfile.mkdtemp(prefix="nfe_dfe_teste_")
    kit = cf.montar_kit(pasta)
    parte_pura()
    certificado_e_ambiente(kit)
    cliente_contra_a_falsa(kit, pasta)
    print("OK - nfe distribuicao: pedido, resposta, certificado, destino e cliente mTLS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
