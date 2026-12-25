# JARVIS GENESIS — Foundation 1.0

## Entrega

Biblioteca de domínio Python isolada para estabelecer dois contratos do JARVIS:

1. Roteamento híbrido por capacidade, modalidade, conectividade, complexidade e sensibilidade.
2. Planejamento e execução supervisionada usando ferramentas explicitamente registradas pelo aplicativo hospedeiro.

## Regras obrigatórias

- Local-first para tarefas simples e dados pessoais.
- Dados secretos nunca são roteados para provedores remotos.
- Dados pessoais só podem sair do dispositivo com autorização explícita do chamador.
- Restrições de privacidade têm precedência sobre a necessidade de informação atual: segredos nunca saem do dispositivo; dados pessoais sem autorização remota não são enviados. Quando atualidade e privacidade entram em conflito, o roteador falha de forma fechada.
- Pesquisa que depende de informação atual exige provedor online compatível.
- Sem internet ou sem permissão remota, somente provedores locais elegíveis podem ser selecionados.
- Fallback nunca mascara falha de autenticação, política ou cancelamento.
- Ferramentas precisam estar em allow-list e ser injetadas pelo host; nomes arbitrários e shell dinâmico não são aceitos.
- Ferramentas de escrita exigem aprovação exata: \`APROVAR PLANO <plan_id>\`.
- Ferramentas destrutivas ou sensíveis exigem uma segunda confirmação exata: \`CONFIRMAR ETAPA <step_id>\`.
- Execução exige os escopos concedidos pelo host. A biblioteca não cria permissões Android.
- Falhas não são apresentadas como sucesso; mensagens brutas de exceção não são persistidas no plano.

## Limites desta entrega

Esta biblioteca não contém adaptadores reais de Ollama, TurboRouter ou outros modelos; não faz chamadas de rede; não pesquisa páginas; não implementa OCR, MediaProjection, STT/TTS, armazenamento persistente, APIs Android ou integração com FastAPI. O host precisa conectar esses adaptadores e fornecer estado de saúde medido.

O roteador toma decisões usando capacidades declaradas pelo host. Não mede sozinho latência nem qualidade do modelo. A biblioteca não treina modelos nem cria inteligência de fronteira a partir do zero.

## Testes

Executar na raiz do pacote:

\`\`\`bash
python -m unittest discover -s tests -v
\`\`\`

Os testes usam provedores e ferramentas simulados. Eles validam políticas do núcleo, não a integração de produção nem o comportamento no Moto G20.

## Integração futura

1. Adaptar o contrato de capacidade aos health checks reais do Neural Core.
2. Inserir o roteador antes da chamada de inferência, sem quebrar contrato de resposta, SSE ou fallback existente.
3. Persistir planos e aprovações no armazenamento autenticado já existente, com escopo por dispositivo/projeto.
4. Conectar somente ferramentas implementadas e testadas pelo host.
5. Validar a integração ponta a ponta e no aparelho antes de promover para produção.

## Estado

Implementação de fundação isolada em branch de desenvolvimento. Não integrada ao app Android, API, Ollama, TurboRouter ou Railway; não é release e não altera a branch \`main\`.
