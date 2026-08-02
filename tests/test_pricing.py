import json
from decimal import Decimal

import pytest

from budget_agent.pricing import (
    ModeloDesconhecido,
    Price,
    Usage,
    estimate_tokens,
    format_usd,
    load_pricing,
    price_for,
)


def test_usage_soma_e_conta_chamadas():
    total = Usage(100, 50, 1) + Usage(200, 25, 1)

    assert total.input_tokens == 300
    assert total.output_tokens == 75
    assert total.total_tokens == 375
    assert total.calls == 2


def test_usage_from_response_le_bloco_usage():
    usage = Usage.from_response({"usage": {"prompt_tokens": 1200, "completion_tokens": 300}})

    assert (usage.input_tokens, usage.output_tokens, usage.calls) == (1200, 300, 1)


def test_usage_from_response_tolera_resposta_sem_usage():
    assert Usage.from_response({}).total_tokens == 0
    assert Usage.from_response(None).total_tokens == 0


def test_custo_usa_decimal_e_nao_erra_no_arredondamento():
    price = Price(input_per_mtok=Decimal("0.30"), output_per_mtok=Decimal("1.20"))

    # 1M de entrada = 0.30 e 1M de saída = 1.20
    assert price.cost(Usage(1_000_000, 1_000_000)) == Decimal("1.50")
    assert price.cost(Usage(1000, 500)) == Decimal("0.0009")


def test_price_for_avisa_quando_o_modelo_nao_tem_preco():
    with pytest.raises(ModeloDesconhecido, match="pricing.json"):
        price_for("modelo-que-nao-existe", {"MiniMax-M3": Price(Decimal("1"), Decimal("1"))})


def test_pricing_json_do_repo_carrega_e_tem_valores_positivos():
    tabela = load_pricing()

    assert tabela, "pricing.json não pode estar vazio"
    for modelo, price in tabela.items():
        assert price.input_per_mtok > 0, modelo
        assert price.output_per_mtok > 0, modelo


def test_pricing_json_e_json_valido(tmp_path):
    from budget_agent.pricing import PRICING_FILE

    json.loads(PRICING_FILE.read_text(encoding="utf-8"))


def test_estimate_tokens_cresce_com_o_tamanho_da_conversa():
    curta = [{"role": "user", "content": "oi"}]
    longa = [{"role": "user", "content": "palavra " * 500}]

    assert estimate_tokens(curta) < estimate_tokens(longa)
    assert estimate_tokens(curta) >= 1


def test_estimate_tokens_conta_tool_calls():
    sem = [{"role": "assistant", "content": ""}]
    com = [{"role": "assistant", "content": "", "tool_calls": [{"id": "1", "function": {"name": "read_url"}}]}]

    assert estimate_tokens(com) > estimate_tokens(sem)


def test_format_usd_mostra_centavos_pequenos():
    assert format_usd(Decimal("0.00042")) == "US$ 0.0004"
