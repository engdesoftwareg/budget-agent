"""Contabilidade de tokens e custo.

Os preços ficam em `pricing.json`, fora do código: tabela de preço muda com
frequência e não deveria exigir um deploy.
"""

import json
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

PRICING_FILE = Path(__file__).resolve().parent.parent / "pricing.json"


@dataclass(frozen=True)
class Usage:
    """Tokens consumidos por uma ou mais chamadas."""

    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0

    @property
    def total_tokens(self):
        return self.input_tokens + self.output_tokens

    def __add__(self, other):
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            calls=self.calls + other.calls,
        )

    @classmethod
    def from_response(cls, payload):
        """Lê o bloco `usage` de uma resposta compatível com a API da OpenAI."""
        usage = (payload or {}).get("usage") or {}
        return cls(
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
            calls=1,
        )


@dataclass(frozen=True)
class Price:
    """Preço em dólares por 1 milhão de tokens."""

    input_per_mtok: Decimal
    output_per_mtok: Decimal

    def cost(self, usage):
        entrada = Decimal(usage.input_tokens) * self.input_per_mtok
        saida = Decimal(usage.output_tokens) * self.output_per_mtok
        return (entrada + saida) / Decimal(1_000_000)


class ModeloDesconhecido(KeyError):
    """Preço pedido para um modelo que não está na tabela."""


def load_pricing(path=PRICING_FILE):
    with open(path, "r", encoding="utf-8") as arquivo:
        bruto = json.load(arquivo)

    return {
        modelo: Price(
            input_per_mtok=Decimal(str(valores["input_per_mtok"])),
            output_per_mtok=Decimal(str(valores["output_per_mtok"])),
        )
        for modelo, valores in bruto.items()
    }


def price_for(modelo, tabela=None):
    tabela = load_pricing() if tabela is None else tabela
    try:
        return tabela[modelo]
    except KeyError:
        raise ModeloDesconhecido(
            "Sem preço para o modelo {!r}. Adicione-o em pricing.json — "
            "cobrar às cegas é pior do que falhar.".format(modelo)
        )


def estimate_tokens(mensagens):
    """Estimativa grosseira (~4 caracteres por token) para checar o orçamento
    ANTES de gastar. Só o `usage` da resposta vale como número real."""
    caracteres = 0
    for mensagem in mensagens:
        conteudo = mensagem.get("content") or ""
        caracteres += len(str(conteudo))
        for chamada in mensagem.get("tool_calls") or []:
            caracteres += len(str(chamada))
    return max(1, caracteres // 4)


def format_usd(valor):
    """Custos aqui são centavos: 4 casas evitam mostrar 'US$ 0.00' para algo
    que de fato foi cobrado."""
    return "US$ {:.4f}".format(valor)


def zero_usage():
    return Usage()


def with_calls(usage, calls):
    return replace(usage, calls=calls)
