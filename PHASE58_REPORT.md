# Phase 58 — Privacidade do Mini Chat durante captura

## Objetivo
Evitar que o conteúdo do Mini Chat seja incluído nos quadros enviados ao núcleo visual enquanto o compartilhamento de tela estiver ativo, sem desligar a captura do aplicativo que está atrás do overlay.

## Implementação
- O OverlayService observa a preferência real jarvis_screen_share/active.
- Enquanto a captura estiver ativa, aplica WindowManager.LayoutParams.FLAG_SECURE somente à janela do Mini Chat (painel ou bolha).
- Quando o compartilhamento termina, remove FLAG_SECURE da janela e restaura o comportamento normal do overlay.
- Se o Mini Chat for aberto durante uma captura já ativa, a flag é aplicada antes de adicionar a janela.
- O listener de preferência é removido no encerramento do serviço.
- A mudança não altera o consentimento de visão remota da Phase 57: allow_remote_screen_vision continua obrigatório para envio remoto.

## Limites e aceite pendente
FLAG_SECURE é a API Android para impedir que o conteúdo de uma janela apareça em capturas. A representação de camadas seguras pode variar por fabricante/versão; alguns dispositivos podem substituir a região protegida por uma área preta em vez de revelar pixels da janela de baixo. Portanto, esta fase implementa a proteção da janela, mas **não declara que o fundo atrás do Mini Chat ficará visível em todos os aparelhos**.

Aceite obrigatório no Moto G20 / Android 11: abrir painel e bolha sobre outro aplicativo, iniciar MediaProjection, conferir os bytes do quadro recebido no Core, confirmar que nenhum texto do Mini Chat aparece e verificar se a área subjacente continua visível. Repetir com captura encerrada, rotação e reabertura do Mini Chat.

## Segurança
- Não captura por acessibilidade nem solicita permissões adicionais.
- Não remove a notificação persistente nem o indicador de captura do Android.
- Não altera o comportamento de janelas de outros aplicativos.
- Não grava nem registra conteúdo de tela nos logs.

## Build e validação
- Android 4.18.0 / versionCode 64.
- Build/CI Android, testes backend e imagens Docker: pendentes nesta branch até execução do GitHub Actions.
- Teste físico no Moto G20: pendente.
- Nenhum deploy Railway ou alteração no volume persistente foi realizado.
