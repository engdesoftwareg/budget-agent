"""A página de demonstração embute os preços para funcionar offline.
Este teste garante que ela não fique defasada em relação ao pricing.json."""

import json
import re
from decimal import Decimal
from pathlib import Path

from budget_agent.pricing import load_pricing

DEMO = Path(__file__).resolve().parent.parent / "docs" / "index.html"


def precos_da_pagina():
    html = DEMO.read_text(encoding="utf-8")
    bloco = re.search(r"const PRECOS = (\{.*?\});", html, re.DOTALL)
    assert bloco, "não achei o objeto PRECOS na página de demonstração"

    bruto = re.sub(r'"?(\w[\w.-]*)"?\s*:', r'"\1":', bloco.group(1))
    return json.loads(bruto)


def test_demo_lista_os_mesmos_modelos_do_pricing_json():
    assert set(precos_da_pagina()) == set(load_pricing())


def test_demo_usa_os_mesmos_valores_do_pricing_json():
    tabela = load_pricing()

    for modelo, valores in precos_da_pagina().items():
        assert Decimal(str(valores["input"])) == tabela[modelo].input_per_mtok, modelo
        assert Decimal(str(valores["output"])) == tabela[modelo].output_per_mtok, modelo
