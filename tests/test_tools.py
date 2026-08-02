import pytest

from budget_agent.tools import UrlBloqueada, html_para_texto, safe_url


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",  # credenciais da AWS
        "http://metadata.google.internal/",
        "http://localhost:8000/admin",
        "http://127.0.0.1/",
        "http://10.0.0.5/",
        "http://192.168.0.1/",
        "http://172.16.0.1/",
        "http://0.0.0.0/",
        "file:///etc/passwd",
        "ftp://exemplo.com/arquivo",
    ],
)
def test_safe_url_bloqueia_alvos_internos_e_esquemas_invalidos(url):
    with pytest.raises(UrlBloqueada):
        safe_url(url)


@pytest.mark.parametrize(
    "url",
    ["https://example.com", "http://example.com/pagina?x=1", "example.com/noticias"],
)
def test_safe_url_aceita_enderecos_publicos(url):
    assert safe_url(url).startswith("http")


def test_safe_url_completa_o_esquema_ausente_com_https():
    assert safe_url("example.com") == "https://example.com"


def test_html_para_texto_ignora_script_e_style():
    html = """
    <html><head><style>body{color:red}</style></head>
    <body><h1>Título</h1><p>Parágrafo visível.</p>
    <script>alert('nao deve aparecer')</script></body></html>
    """

    texto = html_para_texto(html)

    assert "Título" in texto
    assert "Parágrafo visível." in texto
    assert "alert" not in texto
    assert "color:red" not in texto


def test_html_para_texto_respeita_o_limite():
    html = "<p>" + ("a" * 20_000) + "</p>"

    assert len(html_para_texto(html, limite=500)) == 500
