# JARVIS GENESIS 2.4

Este repositório está dedicado ao JARVIS GENESIS. O código Android e o backend privado ficam no pacote base versionado em `.jarvis-payload/`, com correções de fonte aplicadas por `.jarvis-overlay/updates.patch.xz`.

## O que a versão 2.4 entrega
- Interface Android inspirada diretamente na tela JARVIS enviada: Núcleo/Ajustes, reator holográfico, sinal do microfone e Conversa.
- Reconhecimento de voz iniciado pelo usuário; resposta falada por TTS.
- Bolha flutuante iniciada pelo botão de minimizar e protegida por permissão de sobreposição.
- Histórico local criptografado por Android Keystore.
- Backend privado JARVIS Core com autenticação de dispositivo e memória cifrada.
- Inferência em modelo local no servidor via Ollama; não há tela para configurar fornecedor de IA externo.

## Nossa chave
O servidor gera uma chave-mestra aleatória no primeiro boot e cria um token privado para cada aparelho quando o usuário insere o código de pareamento único exibido nos logs. A chave-mestra nunca vai no APK. Não é uma chave de OpenAI, Anthropic ou outro fornecedor. É a autenticação do nosso próprio Core.

## Limites que ficam explícitos
O modelo inicial é `qwen2.5:3b`, um modelo aberto pequeno, não treinado do zero por nós. A API, a autenticação, a memória cifrada e o roteamento são nossos; isso não torna o modelo automaticamente superior aos grandes modelos comerciais. GitHub/Railway exigem OAuth futuro; arquivos dependem de permissão Android; Roblox Studio requer ponte num computador com Studio. Esses conectores não estão operacionais nesta versão.

## APK na nuvem
O workflow **JARVIS GENESIS Android APK** em Actions roda testes do backend e compila `app-debug.apk`. Baixe o artefato `jarvis-genesis-2.4-debug-apk` da execução concluída.

Antes do APK se comunicar com o backend, publique o Core e configure em GitHub → Settings → Secrets and variables → Actions → Variables a variável `JARVIS_CORE_URL` com o domínio HTTPS do serviço. Depois execute novamente o workflow. Sem essa variável, o APK é compilado em modo de espera e informa que o Core ainda não foi implantado.

## Publicar o Core no Railway
1. Conecte este repositório como um serviço Docker, usando o Dockerfile da raiz.
2. Defina a porta do serviço como `8000`.
3. Anexe volumes persistentes em `/data` e `/root/.ollama`.
4. Gere um domínio HTTPS e verifique `/health`.
5. Leia nos logs o código `JARVIS_FIRST_PAIRING_CODE` e informe-o na aba Ajustes do app. O código é de uso único; depois o servidor emite o próximo código.

O primeiro boot baixa `qwen2.5:3b` e pode levar algum tempo. O endpoint `/health` inclui `model_ready`; o Core só está pronto para conversar quando for verdadeiro. Não publique o código de pareamento nem o conteúdo dos logs.

## Privacidade
As conversas e memórias do Core usam AES-GCM com chave persistida em `/data`. O app envia mensagens somente ao domínio HTTPS definido no build. A gravação de voz só começa após ação e permissão do usuário.
