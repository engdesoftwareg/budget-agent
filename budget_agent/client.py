"""Cliente HTTP para APIs compatíveis com /v1/chat/completions.

Sem dependências: só a biblioteca padrão. A chave vem do ambiente e nunca
aparece em log nem em mensagem de erro.
"""

import json
import os
import urllib.error
import urllib.request

URL_PADRAO = "https://api.minimax.io/v1/chat/completions"


class ChatClient:
    def __init__(self, modelo, api_key=None, url=URL_PADRAO, timeout=60):
        chave = api_key or os.environ.get("LLM_API_KEY")
        if not chave:
            raise RuntimeError(
                "Defina LLM_API_KEY no ambiente (ou copie .env.example para .env)."
            )

        self._chave = chave
        self.modelo = modelo
        self.url = url
        self.timeout = timeout

    def complete(self, messages, tools=None):
        corpo = {"model": self.modelo, "messages": messages}
        if tools:
            corpo["tools"] = tools
            corpo["tool_choice"] = "auto"

        requisicao = urllib.request.Request(
            self.url,
            data=json.dumps(corpo).encode("utf-8"),
            headers={
                "Authorization": "Bearer {}".format(self._chave),
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(requisicao, timeout=self.timeout) as resposta:
                bruto = resposta.read().decode("utf-8")
        except urllib.error.HTTPError as erro:
            # Não repassa o corpo cru: ele pode ecoar cabeçalhos de autenticação.
            raise RuntimeError("A API respondeu {}.".format(erro.code))
        except urllib.error.URLError as erro:
            raise RuntimeError("Falha de rede ao chamar a API: {}".format(erro.reason))

        try:
            return json.loads(bruto)
        except ValueError:
            raise RuntimeError("A API não devolveu JSON válido.")

    def __repr__(self):
        return "ChatClient(modelo={!r}, url={!r})".format(self.modelo, self.url)
