# JARVIS GENESIS — Phase 53

**Android:** 4.13.0 / versionCode 59  
**Escopo:** roteamento local-first de privacidade e refinamento do HUD do reator.

## Implementação

- Classificador conservador para marcadores explícitos de credenciais e identificadores pessoais.
- O Neural Core escolhe o Ollama local antes de qualquer geração remota quando o texto contém marcadores sensíveis conhecidos.
- Se o provedor ativo for exclusivamente remoto e não houver fallback local, a solicitação falha de forma segura.
- O roteamento foi integrado tanto à geração normal quanto ao streaming.
- Pedidos públicos continuam usando o provedor configurado.
- Capturas de tela continuam usando o provedor visual configurado explicitamente pelo usuário.
- O ReactorView recebe anéis HUD concêntricos, arcos de varredura e nós de telemetria, mantendo Canvas nativo e sem dependência de imagens adicionais.

## Testes locais

- compileall: PASS.
- unittest discover: 174 testes PASS.
- Sete novos testes cobrem texto público, senha, API key, CPF, fallback local, bloqueio remoto e normalização de acentos.

## Limites

O classificador é lexical e não detecta todos os dados privados possíveis. Ele não inspeciona pixels arbitrários de imagens. O compartilhamento visual continua dependendo do provedor multimodal configurado. Esta fase não treina um novo modelo nem declara raciocínio humano geral.

## Aceite

Build Android, testes backend no ambiente CI e imagens Docker são gates desta branch. Teste físico no Moto G20, deploy de produção e APK release assinado permanecem pendentes. Nenhuma alteração em main, Railway, volume persistente ou Discord.bot.
