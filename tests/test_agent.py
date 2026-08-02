from decimal import Decimal

import pytest

from budget_agent.agent import Agent
from budget_agent.budget import Budget, BudgetExceeded
from budget_agent.pricing import Price

TABELA = {"teste": Price(input_per_mtok=Decimal("1.00"), output_per_mtok=Decimal("2.00"))}


class ClienteFalso:
    """Cliente de mentira: devolve respostas prontas e guarda o que recebeu.

    É o que permite testar o laço inteiro do agente sem rede, sem chave e sem
    gastar um centavo.
    """

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def complete(self, messages, tools=None):
        self.chamadas.append(list(messages))
        return self.respostas.pop(0)


def resposta_texto(conteudo, prompt=100, completion=20):
    return {
        "choices": [{"message": {"role": "assistant", "content": conteudo}}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": completion},
    }


def resposta_ferramenta(nome, argumentos, prompt=100, completion=20):
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {"id": "call_1", "type": "function", "function": {"name": nome, "arguments": argumentos}}
                    ],
                }
            }
        ],
        "usage": {"prompt_tokens": prompt, "completion_tokens": completion},
    }


def montar(respostas, ferramentas=None, **limites):
    limites.setdefault("max_usd", 1.00)
    orcamento = Budget(modelo="teste", tabela=TABELA, **limites)
    cliente = ClienteFalso(respostas)
    return Agent(client=cliente, budget=orcamento, ferramentas=ferramentas or {}), cliente, orcamento


def test_resposta_direta_encerra_o_laco():
    agente, cliente, orcamento = montar([resposta_texto("São 4 graus.")])

    resultado = agente.run("Qual a temperatura?")

    assert resultado["reply"] == "São 4 graus."
    assert len(cliente.chamadas) == 1
    assert orcamento.usage.calls == 1


def test_agente_executa_ferramenta_e_devolve_o_resultado_ao_modelo():
    chamadas_da_ferramenta = []

    def read_url(url):
        chamadas_da_ferramenta.append(url)
        return "conteudo da pagina"

    agente, cliente, _ = montar(
        [resposta_ferramenta("read_url", '{"url": "https://example.com"}'), resposta_texto("Pronto.")],
        ferramentas={"read_url": read_url},
    )

    resultado = agente.run("Leia o site")

    assert chamadas_da_ferramenta == ["https://example.com"]
    assert resultado["reply"] == "Pronto."
    ultima_conversa = cliente.chamadas[-1]
    assert ultima_conversa[-1]["role"] == "tool"
    assert "conteudo da pagina" in ultima_conversa[-1]["content"]


def test_erro_na_ferramenta_volta_como_mensagem_e_nao_derruba_o_agente():
    def read_url(url):
        raise ConnectionError("site fora do ar")

    agente, cliente, _ = montar(
        [resposta_ferramenta("read_url", '{"url": "https://example.com"}'), resposta_texto("Segui sem o site.")],
        ferramentas={"read_url": read_url},
    )

    resultado = agente.run("Leia o site")

    assert resultado["reply"] == "Segui sem o site."
    assert "site fora do ar" in cliente.chamadas[-1][-1]["content"]


def test_ferramenta_desconhecida_nao_quebra_o_laco():
    agente, cliente, _ = montar(
        [resposta_ferramenta("ferramenta_fantasma", "{}"), resposta_texto("ok")],
        ferramentas={},
    )

    assert agente.run("teste")["reply"] == "ok"
    assert "desconhecida" in cliente.chamadas[-1][-1]["content"]


def test_agente_para_antes_de_estourar_o_orcamento():
    agente, cliente, orcamento = montar(
        [resposta_texto("resposta 1", prompt=400_000, completion=100_000)],
        max_usd=0.60,
    )
    agente.run("primeira")

    # A primeira chamada custou 0.60; a próxima é recusada antes de sair.
    agente.client.respostas = [resposta_texto("nunca chega aqui")]
    with pytest.raises(BudgetExceeded):
        agente.run("segunda")

    assert len(cliente.chamadas) == 1, "nenhuma chamada nova pode ter sido feita"


def test_agente_limita_rodadas_de_ferramenta():
    def read_url(url):
        return "conteudo"

    respostas = [resposta_ferramenta("read_url", '{"url": "https://example.com"}') for _ in range(4)]
    agente, _, _ = montar(respostas, ferramentas={"read_url": read_url}, max_usd=10.0)
    agente.max_rounds = 3

    with pytest.raises(BudgetExceeded, match="3 rodadas"):
        agente.run("loop infinito")


def test_agente_recusa_orcamento_invalido():
    with pytest.raises(TypeError, match="Budget"):
        Agent(client=ClienteFalso([]), budget="sem limite")


def test_custo_reportado_bate_com_o_usage_da_api():
    agente, _, orcamento = montar([resposta_texto("oi", prompt=100_000, completion=50_000)])

    resultado = agente.run("oi")

    # 100k * 1.00/1M + 50k * 2.00/1M = 0.20
    assert resultado["cost_usd"] == Decimal("0.20")
    assert orcamento.spent_usd == Decimal("0.20")
