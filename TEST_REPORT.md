# JARVIS GENESIS — Test report (Phase 4 Neural Core)

Development branch: jarvis-genesis/phase-4-neural-core.

## Local validation

- Python compileall: PASS.
- unittest discovery: 18 tests passed, 0 failed.

Existing Phase 3 tests still cover device pairing, key creation/list/revocation/rotation, invalid token rejection, connector status declarations, rate limits, encrypted memory and separate deletion.

New Phase 4 coverage:
1. Ollama request payload and normalized response parsing.
2. Invalid/empty provider response rejection.
3. HTTP failure mapping to ModelUnavailableError.
4. Exact model tag health check.
5. History role filtering and bounded character budget.
6. Memory data JSON framing and budget.
7. NeuralCore retrieval/provider/persistence coordination.
8. No completed-turn persistence when inference fails.
9. Neural settings environment parsing.
10. Invalid temperature/context settings rejection.
11. Authenticated /v1/neural/status response.

## Cloud CI

The Phase 4 branch workflow reconstructs the original source package, applies the existing source patch, the Phase 3 private API patch and the Phase 4 Neural Core patch; then runs compileall, all backend tests and builds the Android debug APK. The official run URL and outcome will be added after GitHub Actions completes.

## Not tested

- Production Railway deployment or a real Ollama generation request.
- Physical Moto G20 install, pairing, chat or floating overlay.
- Android remote key-management UI.
- Semantic/vector memory, planner, tool execution, Forge or Guardian.
- GitHub/Railway OAuth and Roblox desktop bridge.
- Signed release APK.

## Result

Local source reconstruction: PASS. Backend suite: PASS (18/18). Cloud build: pending verification. Production deployment: NOT DONE. Moto G20 acceptance: NOT TESTED.
