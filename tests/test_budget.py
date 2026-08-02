from decimal import Decimal

import pytest

from budget_agent.budget import Budget, BudgetExceeded
from budget_agent.pricing import Price, Usage

TABELA = {"teste": Price(input_per_mtok=Decimal("1.00"), output_per_mtok=Decimal("2.00"))}


def budget(**kwargs):
    kwargs.setdefault("tabela", TABELA)
    return Budget(modelo="teste", **kwargs)


def test_budget_exige_pelo_menos_um_limite():
    with pytest.raises(ValueError, match="ao menos um limite"):
        Budget(modelo="teste", tabela=TABELA)


def test_check_permite_chamada_dentro_do_teto():
    orcamento = budget(max_usd=1.00)

    orcamento.check([{"role": "user", "content": "oi"}], max_output_tokens=100)  # não levanta


def test_check_barra_antes_de_gastar_quando_estoura_o_teto_em_dolar():
    orcamento = budget(max_usd=0.0001)
    conversa = [{"role": "user", "content": "x" * 40_000}]

    with pytest.raises(BudgetExceeded, match="acima do teto"):
        orcamento.check(conversa, max_output_tokens=2000)

    assert orcamento.usage.calls == 0, "nada pode ser cobrado quando a checagem recusa"


def test_check_barra_por_limite_de_tokens():
    orcamento = budget(max_tokens=100)

    with pytest.raises(BudgetExceeded, match="acima do limite"):
        orcamento.check([{"role": "user", "content": "y" * 4000}], max_output_tokens=50)


def test_check_barra_por_numero_de_chamadas():
    orcamento = budget(max_calls=2)
    orcamento.record(Usage(10, 10, 1))
    orcamento.record(Usage(10, 10, 1))

    with pytest.raises(BudgetExceeded, match="2 chamadas"):
        orcamento.check([{"role": "user", "content": "oi"}])


def test_gasto_acumulado_e_restante():
    orcamento = budget(max_usd=1.00)
    orcamento.record(Usage(input_tokens=100_000, output_tokens=50_000, calls=1))

    # 100k * 1.00/1M + 50k * 2.00/1M = 0.10 + 0.10 = 0.20
    assert orcamento.spent_usd == Decimal("0.20")
    assert orcamento.remaining_usd == Decimal("0.80")


def test_limite_acumula_entre_chamadas():
    orcamento = budget(max_usd=Decimal("0.25"))
    orcamento.record(Usage(input_tokens=200_000, output_tokens=0, calls=1))  # gastou 0.20

    with pytest.raises(BudgetExceeded):
        orcamento.check([{"role": "user", "content": "z" * 400_000}], max_output_tokens=0)


def test_report_traz_os_numeros_essenciais():
    orcamento = budget(max_usd=1.00)
    orcamento.record(Usage(1000, 500, 1))

    texto = orcamento.report()

    assert "chamadas: 1" in texto
    assert "1500" in texto
    assert "US$" in texto
    assert "restante" in texto
