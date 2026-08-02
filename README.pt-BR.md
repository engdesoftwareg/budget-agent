# budget-agent

[![tests](https://github.com/engdesoftwareg/budget-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/engdesoftwareg/budget-agent/actions/workflows/tests.yml)
[![python](https://img.shields.io/badge/python-3.9%20%7C%203.11%20%7C%203.12-blue)](https://github.com/engdesoftwareg/budget-agent/actions/workflows/tests.yml)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[▶ Demonstração ao vivo](https://engdesoftwareg.github.io/budget-agent/)** · [English version](README.md)

Agente de LLM com ferramentas e **teto de gasto obrigatório**. Sem dependências: só a biblioteca padrão do Python.

```bash
python3 -m budget_agent "Resuma as manchetes de https://example.com" --max-usd 0.05
```

## Problema

Um agente que chama ferramentas entra em laço: modelo → ferramenta → modelo → ferramenta. Cada volta manda a conversa inteira de novo, então o custo cresce de forma **quadrática**, não linear.

Um bug de laço infinito num agente não trava a máquina — ele esvazia o crédito da API silenciosamente e você só descobre na fatura. A maioria dos exemplos de agente que se encontra por aí conta os tokens *depois* da chamada, o que é um relatório do prejuízo, não um controle.

## Solução

O orçamento é verificado **antes** de cada chamada sair, nunca depois:

```python
from budget_agent import Agent, Budget, ChatClient

budget = Budget(modelo="MiniMax-M3", max_usd=0.05, max_calls=6)
agente = Agent(client=ChatClient("MiniMax-M3"), budget=budget, ferramentas={"read_url": read_url})

resultado = agente.run("Qual a manchete principal de example.com?")
print(resultado["reply"], budget.report())
# chamadas: 3 | tokens: 4210 entrada + 380 saída = 4590 | custo: US$ 0.0017 | restante: US$ 0.0483
```

Decisões que valem explicar numa entrevista:

- **Estimativa pessimista antes, número real depois.** O `check()` projeta o pior caso (conversa atual + `max_output_tokens`) e recusa se estourar; o `record()` corrige com o `usage` que a API devolveu. Errar para mais antes de gastar é barato; errar para menos é que custa.
- **`Decimal`, nunca `float`.** Dinheiro com ponto flutuante acumula erro a cada soma. Preço é `Decimal` do começo ao fim.
- **Modelo sem preço é erro, não estimativa.** `price_for()` levanta `ModeloDesconhecido` em vez de assumir zero — cobrar às cegas é pior do que falhar.
- **Tabela de preços fora do código** (`pricing.json`): preço muda toda hora e não deveria exigir um deploy.
- **A URL vem do modelo, logo é entrada não confiável.** O `safe_url()` bloqueia `localhost`, faixas privadas (10.x, 192.168.x, 172.16–31.x) e principalmente `169.254.169.254` — o endereço de metadados da AWS/GCP, por onde vazam credenciais de nuvem. Também recusa esquemas como `file://`.
- **Ferramenta que falha vira mensagem, não crash.** O erro volta para o modelo como resultado da ferramenta, e ele segue com o que tem.
- **Três tetos independentes:** `max_usd`, `max_tokens` e `max_calls`. Pelo menos um é obrigatório — não existe agente "sem limite" por esquecimento.

> ⚠️ Os valores de `pricing.json` são um ponto de partida. **Confira o preço atual na página do seu provedor** e ajuste antes de confiar no número — a tabela é sua, não minha.

## Como rodar

```bash
git clone https://github.com/engdesoftwareg/budget-agent.git
cd budget-agent

cp .env.example .env       # coloque sua LLM_API_KEY aqui
export LLM_API_KEY="sua-chave"

python3 -m budget_agent "sua pergunta" --max-usd 0.05
```

Opções: `--modelo` · `--max-usd` · `--max-tokens` · `--max-calls` · `--url` (qualquer endpoint compatível com `/v1/chat/completions`: MiniMax, OpenAI, Groq…).

A chave sai do ambiente ou do `.env`, jamais do código. Quando a API responde erro, o programa mostra só o código HTTP — o corpo da resposta pode ecoar cabeçalhos de autenticação.

## Testes

```bash
pip install -r requirements-dev.txt
pytest -q
```

**44 testes, ~0,1 s, zero chamadas de rede.** O laço do agente é testado com um cliente falso que devolve respostas prontas, então dá para verificar o comportamento com ferramentas, erros e estouro de orçamento sem gastar um centavo nem precisar de chave.

Cobrem: aritmética de custo em `Decimal`, estimativa de tokens, os três tipos de teto (e a garantia de que **nada é cobrado quando a checagem recusa**), execução e falha de ferramentas, limite de rodadas, 10 URLs maliciosas que o `safe_url()` precisa bloquear, e uma checagem de que a página de demonstração nunca fica defasada em relação ao `pricing.json`.

Esses testes já pagaram: pegaram um bug real em que `file:///etc/passwd` escapava do filtro, porque o código prefixava `https://` às cegas quando não reconhecia o esquema.

CI em **Python 3.9, 3.11 e 3.12** a cada push e pull request.

## Resultado

O agente executa o ciclo completo — pergunta, leitura de página, resposta — **sem nunca ultrapassar o teto definido**, e informa ao fim quanto custou, em tokens e em dólares.

Na prática: um laço infinito de ferramentas para na rodada configurada e levanta `BudgetExceeded`, em vez de continuar queimando crédito até alguém perceber.

## Licença

MIT
