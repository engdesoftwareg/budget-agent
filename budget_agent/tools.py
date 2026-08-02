"""Ferramentas que o modelo pode chamar.

A URL vem do modelo, que por sua vez leu conteúdo da internet: é entrada
NÃO CONFIÁVEL. Por isso o endereço passa por uma lista de bloqueio antes de
qualquer requisição — sem isso, um texto malicioso numa página pode fazer o
agente buscar `http://169.254.169.254/` e vazar credenciais da nuvem.
"""

import re
from html.parser import HTMLParser
from urllib.parse import urlparse

HOSTS_BLOQUEADOS = re.compile(
    r"""^(
        localhost | .*\.localhost | .*\.internal | metadata\.google\.internal |
        \[::1\] |
        127\..* | 10\..* | 192\.168\..* | 172\.(1[6-9]|2\d|3[01])\..* |
        169\.254\..* | 0\..*
    )$""",
    re.IGNORECASE | re.VERBOSE,
)


class UrlBloqueada(ValueError):
    """URL recusada por apontar para a rede interna ou usar esquema inválido."""


def safe_url(bruto):
    """Devolve a URL normalizada ou levanta UrlBloqueada."""
    # Só completa com https quando NÃO houver esquema. Prefixar às cegas
    # transformaria "file:///etc/passwd" em algo que passa pela checagem.
    tem_esquema = re.match(r"^[a-z][a-z0-9+.-]*:", bruto.strip(), re.IGNORECASE)
    endereco = bruto.strip() if tem_esquema else "https://" + bruto.strip()
    partes = urlparse(endereco)

    if partes.scheme not in ("http", "https"):
        raise UrlBloqueada("Esquema não permitido: {}".format(partes.scheme))

    host = (partes.hostname or "").lower()
    if not host:
        raise UrlBloqueada("URL sem host: {!r}".format(bruto))
    if HOSTS_BLOQUEADOS.match(host) or host.startswith("fc") or host.startswith("fd"):
        raise UrlBloqueada("Host de rede interna bloqueado: {}".format(host))

    return endereco


class _ExtratorDeTexto(HTMLParser):
    """Tira o texto visível do HTML, ignorando script/style."""

    IGNORADAS = {"script", "style", "noscript", "head"}
    QUEBRAS = {"p", "br", "h1", "h2", "h3", "li", "tr", "div"}

    def __init__(self):
        HTMLParser.__init__(self)
        self.partes = []
        self._ignorando = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORADAS:
            self._ignorando += 1
        elif tag in self.QUEBRAS:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in self.IGNORADAS and self._ignorando:
            self._ignorando -= 1

    def handle_data(self, data):
        if not self._ignorando and data.strip():
            self.partes.append(data.strip())

    def texto(self):
        bruto = " ".join(self.partes)
        bruto = re.sub(r"[ \t]+", " ", bruto)
        return re.sub(r"\n\s*\n+", "\n", bruto).strip()


def html_para_texto(html, limite=7000):
    extrator = _ExtratorDeTexto()
    extrator.feed(html)
    return extrator.texto()[:limite]
