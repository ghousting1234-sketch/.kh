# JARVIS GENESIS — Phase 30

O nome oficial continua sendo **JARVIS GENESIS**.

## Phase 30 — Contingência para respostas remotas inválidas

- Quando o provedor remoto responde HTTP 200, mas entrega conteúdo vazio ou incompatível, o backend tenta o modelo local de contingência.
- O mesmo comportamento vale para streaming, desde que nenhum token remoto tenha sido exibido.
- Se o provedor já transmitiu parte da resposta, o backend não inicia uma segunda resposta e evita misturar conteúdos.
- Falhas de autenticação continuam sem fallback silencioso.
- Nenhuma mensagem do usuário, resposta do modelo ou chave de API é adicionada aos logs por esta correção.

## Compatibilidade e validação

- A alteração é somente no backend; o APK Phase 29 já instalado continua compatível e não precisa ser reinstalado por causa desta correção.
- Testes locais do backend: 86 aprovados, incluindo casos específicos para payload vazio e streaming inválido.
- O resultado final de CI e o deploy de produção serão considerados concluídos somente após as respectivas verificações.

## Recursos protegidos

Preserve o volume persistente `myx-frs-data` em `/mnt/frs-data`. O projeto separado Discord.bot não faz parte do JARVIS e não deve ser alterado. Nunca coloque `JARVIS_CONTROL_TOKEN`, API Keys, códigos de pareamento ou tokens em commits, APKs, HTML ou logs.
