## 3.5.1 — Phase 18: Visual Identity + Floating Mini Chat
- Reuses the existing reactor image as the app icon, launch background, darkened Hub wallpaper, top-level mark and floating Mini Chat visual.
- Adds an image-backed minimize action and a draggable image bubble while preserving the existing overlay lifecycle and click-to-reopen behavior.
- Advances Android versionCode to 36 / versionName 3.5.1.
- Keeps the private FastAPI gateway as the app's only API endpoint; third-party model providers remain optional and key-protected on the server.
- Configures the lightweight Ollama vision candidate `smolvlm:256m` with a single loaded model and zero vision keep-alive; actual download/readiness and screen-share inference must be verified after deployment.

## 3.5.0 — Phase 16: Control Center & Provider Gateway
- Added responsive private Control Center at `/console` with live health, telemetry, runtime motor settings, provider configuration and security guidance.
- Added separate administrative token auth, rate limits, server-side AES-GCM persistence and secret redaction.
- Added bounded live runtime settings and OpenAI-compatible text, image and streaming provider adapter.
- Added no-generation provider catalog tests and explicit opt-in activation; external API usage may incur third-party costs.
- Added phase16 unit tests and production Docker patch integration.

# Changelog

## 3.4.1 — Phase 15: User-consented Screen Vision

- Added Android MediaProjection screen sharing, started only after an in-app disclosure and Android system consent.
- Added a dedicated foreground service with persistent notification, visible system capture indicator, and Stop action.
- Captures downscaled JPEG frames up to 640 px wide every 3.5 seconds while sharing is active.
- Added authenticated `/v1/vision/frame` and `/v1/vision/stop` endpoints.
- Keeps the most recent frame in process memory for 12 seconds; no screenshot is written to disk or chat history.
- Added configurable `OLLAMA_VISION_MODEL`, optional bounded download and independent setup status; text-only models are never reported as visual-ready.
- Added a shared Ollama generation lock so text and vision models do not infer simultaneously.
- Adds screen-aware prompt guidance for Roblox/Luau and social-discussion tasks while treating on-screen text as untrusted data.
- Added image size/MIME validation, frame rate limiting, and regression tests.

## 3.4.0 — Phase 14: Cold-start Recovery
- Added explicit model startup states, bounded waits and retries, post-download tag verification, and Android health polling.

## 3.3.0 — Phase 13: Streaming Progress Heartbeats
- Sends a progress SSE event every 12 seconds while waiting for the next model event.
- Android displays elapsed processing independently from assistant answer text.

## 3.2.0 — Phase 12: Bounded Inference Queue
- Configurable pending request cap; early overload rejection and queue counters.

## 3.1.0 — Phase 11: Neural Telemetry
- Bounded private latency and outcome metrics without conversation contents.

## 3.0.0 — Phase 10: Controlled Streaming Cancellation
- User cancellation disconnects the active stream; partial responses are not persisted as completed turns.

## 2.9.0 — Phase 9: Streaming Neural Responses
- Added authenticated SSE chat endpoint and incremental Android display.

## 2.8.0 — Phase 8: Neural Health + Animated Reactor
- Added accurate API/Ollama/model readiness and native Canvas reactor animation.


## 3.6.1 — Restauração do vínculo e navegação por Slider
- Restaurado e destacado no topo de Ajustes o cartão de vínculo do dispositivo Android, com entrada do código de uso único e chamada ao endpoint seguro de pareamento já existente.
- Criada uma área rolável para todas as abas do painel, evitando que botões e opções inferiores fiquem cortados em telas pequenas.
- Adicionado um Slider vertical ciano no canto direito da área de controles, sincronizado com a rolagem e arrastável para navegar diretamente pelo conteúdo.
- Ajustado o File Forge para usar a mesma rolagem, sem rolagens internas conflitantes.
- Mantidos o pareamento de uso único, a autenticação do dispositivo e o armazenamento criptografado da chave TurboRouter.
