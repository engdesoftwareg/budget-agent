"""CLI: python3 -m budget_agent "sua pergunta" --max-usd 0.05"""

import argparse
import sys
import urllib.request

from .agent import Agent
from .budget import Budget, BudgetExceeded
from .client import ChatClient
from .tools import UrlBloqueada, html_para_texto, safe_url


def read_url(url):
    """Ferramenta exposta ao modelo: abre a página e devolve o texto visível."""
    endereco = safe_url(url)  # UrlBloqueada vira erro de ferramenta, não crash
    requisicao = urllib.request.Request(
        endereco, headers={"User-Agent": "budget-agent/1.0", "Accept": "text/html"}
    )
    with urllib.request.urlopen(requisicao, timeout=15) as resposta:
        html = resposta.read().decode("utf-8", errors="replace")
    return {"url": endereco, "content": html_para_texto(html)}


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="budget_agent",
        description="Agente com ferramentas e teto de gasto obrigatório.",
    )
    parser.add_argument("pergunta", help="O que perguntar ao modelo.")
    parser.add_argument("--modelo", default="MiniMax-M3")
    parser.add_argument("--max-usd", type=float, default=0.05, help="Teto de gasto. Padrão: 0.05")
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--max-calls", type=int, default=6)
    parser.add_argument("--url", default=None, help="Endpoint compatível com OpenAI.")
    args = parser.parse_args(argv)

    try:
        budget = Budget(
            modelo=args.modelo,
            max_usd=args.max_usd,
            max_tokens=args.max_tokens,
            max_calls=args.max_calls,
        )
        cliente = ChatClient(modelo=args.modelo, url=args.url) if args.url else ChatClient(args.modelo)
        agente = Agent(client=cliente, budget=budget, ferramentas={"read_url": read_url})
        resultado = agente.run(args.pergunta)
    except BudgetExceeded as erro:
        print("Orçamento: {}".format(erro), file=sys.stderr)
        return 2
    except (RuntimeError, UrlBloqueada) as erro:
        print("Erro: {}".format(erro), file=sys.stderr)
        return 1

    print(resultado["reply"])
    print("\n---\n{}".format(budget.report()), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
