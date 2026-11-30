"""Ambiente Nacional da NF-e FALSO para os testes da spec 029.

Servidor HTTPS em 127.0.0.1 (porta efemera, so durante o teste) que EXIGE
certificado de cliente da AC de teste, como o NFeDistribuicaoDFe exige o
certificado do interessado. Implementa o que a busca usa: `consChNFe`.

Regras copiadas da NT 2014.002 (v1.15):

  * CNPJ-base do certificado diferente do CNPJ consultado -> 593;
  * chave desconhecida -> 137;
  * nota "manifestada" -> 138 com procNFe; sem manifestacao -> 138 com resNFe;
  * mais de 20 consultas por chave por hora no mesmo CNPJ -> 656.

`programar(...)` enfileira comportamentos para os proximos pedidos: um cStat
("656", "653", "108"...), "demorar", "http_500", "lixo", "chave_trocada".
Tudo o que chegou fica em `pedidos` para o teste conferir.
"""

from __future__ import annotations

import base64
import gzip
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cryptography import x509
from lxml import etree

from auditoria_fiscal.core import nfse_certificado as nc

NS = "http://www.portalfiscal.inf.br/nfe"
NS_WSDL = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe"
NS_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
ACAO = f'"{NS_WSDL}/nfeDistDFeInteresse"'

MOTIVOS = {
    "108": "Servico Paralisado Momentaneamente (curto prazo)",
    "137": "Nenhum documento localizado",
    "138": "Documento(s) localizado(s)",
    "215": "Rejeicao: Falha no schema XML",
    "593": "Rejeicao: CNPJ-Base consultado difere do CNPJ-Base do Certificado Digital",
    "632": "Rejeicao: Solicitacao fora de prazo, a NF-e nao esta mais disponivel para download",
    "640": "Rejeicao: CNPJ/CPF do interessado nao possui permissao para consultar esta NF-e",
    "653": "Rejeicao: NF-e Cancelada, arquivo indisponivel para download",
    "656": "Rejeicao: Consumo Indevido. Ultrapassou o limite de 20 consultas por hora. Tente apos 1 hora",
}


def _b64gz(dado: bytes) -> str:
    return base64.b64encode(gzip.compress(dado)).decode("ascii")


def resumo_nfe(chave: str, *, nome: str = "FORNECEDOR FICTICIO SA",
               valor: str = "1000.00", emissao: str = "2026-10-05") -> bytes:
    return (f'<resNFe xmlns="{NS}" versao="1.01"><chNFe>{chave}</chNFe>'
            f"<CNPJ>{chave[6:20]}</CNPJ><xNome>{nome}</xNome><IE>123456789</IE>"
            f"<dhEmi>{emissao}T10:00:00-03:00</dhEmi><tpNF>1</tpNF>"
            f"<vNF>{valor}</vNF><digVal>AAAAAAAAAAAAAAAAAAAAAAAAAAA=</digVal>"
            f"<dhRecbto>{emissao}T10:05:00-03:00</dhRecbto>"
            "<nProt>135260000000001</nProt><cSitNFe>1</cSitNFe></resNFe>"
            ).encode("utf-8")


class SefazDfeFalsa:
    def __init__(self, kit, *, atraso: float = 3.0, limite: int = 20):
        self.kit = kit
        self.atraso = atraso
        self.limite = limite
        self.notas: dict[str, bytes] = {}       # chave -> procNFe
        self.manifestadas: set[str] = set()
        self.programado: list = []
        self.pedidos: list[dict] = []           # o que chegou, na ordem
        self.cnpjs_conexao: list[str | None] = []
        self._consultas: dict[str, int] = {}    # CNPJ -> consultas contadas
        self._trava = threading.Lock()
        self._servidor = None

    def publicar(self, chave: str, xml: bytes, *, manifestada: bool) -> None:
        self.notas[chave] = xml
        if manifestada:
            self.manifestadas.add(chave)

    def programar(self, *comportamentos) -> None:
        self.programado.extend(comportamentos)

    def iniciar(self) -> str:
        falsa = self

        class Handler(_Handler):
            sefaz = falsa

        servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        contexto.load_cert_chain(self.kit.servidor_pem, self.kit.servidor_chave)
        contexto.verify_mode = ssl.CERT_REQUIRED
        contexto.load_verify_locations(self.kit.ca_pem)
        servidor.socket = contexto.wrap_socket(servidor.socket, server_side=True)
        self._servidor = servidor
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        return (f"https://127.0.0.1:{servidor.server_address[1]}"
                "/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx")

    def parar(self) -> None:
        if self._servidor:
            self._servidor.shutdown()
            self._servidor.server_close()


class _Handler(BaseHTTPRequestHandler):
    sefaz: SefazDfeFalsa
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def _enviar(self, status: int, corpo: bytes, tipo: str = "text/xml; charset=utf-8"):
        try:
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        except (OSError, ssl.SSLError):
            pass                    # o cliente desistiu de esperar (teste de tempo)

    def _retorno(self, c_stat: str, documentos: list[tuple[str, bytes]] = ()):
        lote = ""
        if documentos:
            lote = "<loteDistDFeInt>" + "".join(
                f'<docZip NSU="{i:015d}" schema="{esquema}">{_b64gz(xml)}</docZip>'
                for i, (esquema, xml) in enumerate(documentos, start=1)
            ) + "</loteDistDFeInt>"
        corpo = (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<soap:Envelope xmlns:soap="{NS_SOAP}"><soap:Body>'
            f'<nfeDistDFeInteresseResponse xmlns="{NS_WSDL}">'
            "<nfeDistDFeInteresseResult>"
            f'<retDistDFeInt xmlns="{NS}" versao="1.01"><tpAmb>2</tpAmb>'
            f"<verAplic>Falsa-1</verAplic><cStat>{c_stat}</cStat>"
            f"<xMotivo>{MOTIVOS.get(c_stat, 'Rejeicao')}</xMotivo>"
            f"<dhResp>{time.strftime('%Y-%m-%dT%H:%M:%S-03:00')}</dhResp>"
            "<ultNSU>000000000000000</ultNSU><maxNSU>000000000000000</maxNSU>"
            f"{lote}</retDistDFeInt>"
            "</nfeDistDFeInteresseResult></nfeDistDFeInteresseResponse>"
            "</soap:Body></soap:Envelope>").encode("utf-8")
        self._enviar(200, corpo)

    def do_POST(self):
        sefaz = self.sefaz
        der = self.connection.getpeercert(binary_form=True)
        cnpj_cert = (nc.cnpj_do_certificado(x509.load_der_x509_certificate(der))
                     if der else None)
        sefaz.cnpjs_conexao.append(cnpj_cert)
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        registro = {"caminho": self.path, "acao": self.headers.get("SOAPAction"),
                    "tipo": self.headers.get("Content-Type"), "corpo": corpo}
        sefaz.pedidos.append(registro)
        if self.path != "/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx":
            return self._enviar(404, b"rota")
        try:
            raiz = etree.fromstring(corpo)
            pedido = raiz.find(f"{{{NS_SOAP}}}Body/{{{NS_WSDL}}}nfeDistDFeInteresse/"
                               f"{{{NS_WSDL}}}nfeDadosMsg/{{{NS}}}distDFeInt")
            filhos = [etree.QName(f).localname for f in pedido]
            chave = pedido.findtext(f"{{{NS}}}consChNFe/{{{NS}}}chNFe")
            cnpj = pedido.findtext(f"{{{NS}}}CNPJ")
            valido = (pedido.get("versao") == "1.01"
                      and filhos == ["tpAmb", "cUFAutor", "CNPJ", "consChNFe"]
                      and len(chave or "") == 44 and len(cnpj or "") == 14
                      and self.headers.get("SOAPAction") == ACAO
                      and b"<ns" not in corpo)
        except Exception:  # noqa: BLE001
            valido, chave, cnpj = False, None, None
        registro.update(chave=chave, cnpj=cnpj, valido=valido)
        if not valido:
            return self._retorno("215")

        programado = sefaz.programado.pop(0) if sefaz.programado else None
        if programado == "http_500":
            return self._enviar(500, b"falha interna")
        if programado == "lixo":
            return self._enviar(200, b"isto nao e xml")
        if programado == "demorar":
            time.sleep(sefaz.atraso)
        elif isinstance(programado, str) and programado.isdigit():
            return self._retorno(programado)

        if not cnpj_cert or cnpj_cert[:8] != cnpj[:8]:
            return self._retorno("593")
        with sefaz._trava:
            usadas = sefaz._consultas.get(cnpj, 0) + 1
            sefaz._consultas[cnpj] = usadas
        if usadas > sefaz.limite:
            return self._retorno("656")
        xml = sefaz.notas.get(chave)
        if xml is None:
            return self._retorno("137")
        if programado == "chave_trocada":
            outra = next(c for c in sefaz.notas if c != chave)
            return self._retorno("138", [("procNFe_v4.00.xsd", sefaz.notas[outra])])
        if chave in sefaz.manifestadas:
            return self._retorno("138", [("procNFe_v4.00.xsd", xml)])
        return self._retorno("138", [("resNFe_v1.01.xsd", resumo_nfe(chave))])
