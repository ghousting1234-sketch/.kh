# JARVIS GENESIS — Phase 22: TurboRouter direto

## Alterações
- Base fixa do provedor: `https://turborouter.net/v1`.
- Removida a dependência de `GET /models`; a conexão não exige catálogo nem faz geração de teste.
- A geração usa o adaptador OpenAI-compatible existente em `POST /chat/completions` com `Authorization: Bearer <API_KEY>`.
- Uma única chave `sk-...` é armazenada criptografada e compartilhada ao alternar FABLE/OPUS.
- IDs configurados: `claude-fable-5` e `claude-opus-5`.
- Nenhuma chave é retornada ao app, incluída em logs ou armazenada no repositório.

## Testes
- `python -m compileall -q app tests`: aprovado.
- `python -m unittest discover -s tests -q`: 72 testes aprovados.
- Os testes confirmam URL-base, ausência de chamada `/models` ao conectar, alternância de família preservando a mesma chave e fluxo `/chat/completions` com Bearer.

## Limitação
- O ID `claude-fable-5` veio do exemplo fornecido. O ID `claude-opus-5` é a convenção configurada para a opção OPUS e ainda precisa ser confirmado pelo catálogo/documentação do provedor; não foi feita geração real para evitar consumo de créditos sem consentimento.
