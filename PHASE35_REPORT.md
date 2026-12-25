# JARVIS GENESIS — Phase 35 validation report

**Branch:** jarvis-genesis/phase-31-conversations-memory
**Scope:** project-scoped memory with explicit opt-in and device isolation.

## Delivered
- Additive SQLite migration adds projects, conversation.project_id and memory.project_id/kind without rewriting existing encrypted bodies.
- Projects are scoped by device; create/list/update/delete endpoints expose only metadata and opt-in status.
- Memory categories: fact, preference, decision, requirement and task.
- Each project defaults to memory_enabled=false. Project memories and cross-session project recall are not loaded into the model until the owner explicitly enables the project memory setting.
- Global memories remain global. Project chat history is excluded from cross-session retrieval while project memory is disabled; the active session's normal transcript remains usable.
- A session can be attached to or detached from a project. Chat, stream and planning APIs derive scope from session metadata.
- Explicit remember requests within a project session are stored under that project.
- Project deletion removes project-scoped memories and unlinks conversations, while preserving encrypted message history.
- Android Memory tab adds project creation, explicit memory toggle, conversation-to-project linking, scoped memory creation and typed memory editing.

## Local validation
| Check | Result |
|---|---|
| Python compileall | PASS |
| Backend unittest discovery | PASS — 105 tests |
| Legacy schema migration preserves encrypted memory and sessions | PASS |
| Device/project isolation and explicit opt-in | PASS |
| Project assignment to chat and reasoning | PASS |
| Memory CRUD, kind validation and project deletion semantics | PASS |
| Android Gradle build | PASS — PR workflow #224 (51626306554), artifact 17784258199 |
| Production Docker build | PASS — PR workflow #224 (51626306554), step 13 |
| Moto G20 UI/runtime acceptance | Not performed |

## Security and limits
- No project-specific memory is injected unless that project has memory_enabled=true.
- Disabling project memory does not delete stored project memories.
- Deleting a project removes only its scoped memories and unlinks its sessions; encrypted message history is preserved.
- No production migration or deployment was run; no persistent volume operation or secret change was made.
- No live TurboRouter generation or authenticated physical-device test has been run.


## CI validation

Phase35 source and Docker/Android reconstruction are now wired into the official GitHub Actions workflow. The full CI run is pending; no APK or Docker pass is claimed for this phase until that workflow succeeds.


## CI failure and correction

Workflow #212 (#51625402594) reconstructed the project and passed all 105 backend tests. Kotlin compilation then reported: a literal line break inside a string and two unsupported `singleLine` property references on EditText. Both were corrected (`\n` escape and `setSingleLine(true)`). The large project-memory patch was restored to its previously validated byte stream; the three Kotlin fixes are now carried in a separate small `phase35-android-hotfix.patch.xz.b64`, applied immediately after the main Phase35 patch in both GitHub Actions and Docker. The hotfix alone applies cleanly to the original Phase35 CI source and backend tests remain 105/105. Workflow #222 must confirm reassembly, 105 tests, APK and Docker before Phase35 can be accepted.


## Final CI acceptance

PR workflow #224 completed successfully: source reconstruction passed; all 105 backend tests passed; the Android debug APK compiled and uploaded (artifact 17784258199); the reconstructed source artifact was uploaded (17784806570); and the production Docker image build passed. The original Kotlin UI issues were fixed in a separate hotfix patch and the valid compressed main Phase35 patch was restored before this accepted run.
