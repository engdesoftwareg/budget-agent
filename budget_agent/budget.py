"""Trava de orçamento.

A regra central: a checagem acontece ANTES da chamada. Descobrir que estourou
o limite depois de gastar não é controle de custo, é relatório.
"""

from decimal import Decimal

from .pricing import Usage, estimate_tokens, format_usd, price_for


class BudgetExceeded(RuntimeError):
    """Levantada quando a próxima chamada passaria de um limite."""


class Budget:
    def __init__(self, modelo, max_usd=None, max_tokens=None, max_calls=None, tabela=None):
        if max_usd is None and max_tokens is None and max_calls is None:
            raise ValueError("Defina ao menos um limite: max_usd, max_tokens ou max_calls.")

        self.modelo = modelo
        self.max_usd = None if max_usd is None else Decimal(str(max_usd))
        self.max_tokens = max_tokens
        self.max_calls = max_calls
        self.price = price_for(modelo, tabela)
        self.usage = Usage()

    @property
    def spent_usd(self):
        return self.price.cost(self.usage)

    @property
    def remaining_usd(self):
        if self.max_usd is None:
            return None
        return self.max_usd - self.spent_usd

    def check(self, mensagens, max_output_tokens=0):
        """Simula o pior caso da próxima chamada e recusa se estourar."""
        if self.max_calls is not None and self.usage.calls >= self.max_calls:
            raise BudgetExceeded(
                "Limite de {} chamadas atingido.".format(self.max_calls)
            )

        previsto = Usage(
            input_tokens=estimate_tokens(mensagens),
            output_tokens=max_output_tokens,
            calls=1,
        )
        projetado = self.usage + previsto

        if self.max_tokens is not None and projetado.total_tokens > self.max_tokens:
            raise BudgetExceeded(
                "A próxima chamada chegaria a {} tokens, acima do limite de {}.".format(
                    projetado.total_tokens, self.max_tokens
                )
            )

        if self.max_usd is not None:
            custo_projetado = self.price.cost(projetado)
            if custo_projetado > self.max_usd:
                raise BudgetExceeded(
                    "A próxima chamada chegaria a {}, acima do teto de {}.".format(
                        format_usd(custo_projetado), format_usd(self.max_usd)
                    )
                )

    def record(self, usage):
        """Soma o consumo real informado pela API."""
        self.usage = self.usage + usage
        return self.usage

    def report(self):
        linhas = [
            "chamadas: {}".format(self.usage.calls),
            "tokens: {} entrada + {} saída = {}".format(
                self.usage.input_tokens, self.usage.output_tokens, self.usage.total_tokens
            ),
            "custo: {}".format(format_usd(self.spent_usd)),
        ]
        if self.max_usd is not None:
            linhas.append("restante: {}".format(format_usd(self.remaining_usd)))
        return " | ".join(linhas)
