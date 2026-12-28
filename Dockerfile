FROM ollama/ollama:latest

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip ca-certificates bash patch xz-utils \
    && rm -rf /var/lib/apt/lists/*

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

COPY .jarvis-payload/ /tmp/jarvis-payload/
COPY .jarvis-overlay/updates.patch.xz /tmp/updates.patch.xz
COPY .jarvis-overlay/phase3.patch.xz.b64 /tmp/phase3.patch.xz.b64
COPY .jarvis-overlay/phase4.patch.xz.b64 /tmp/phase4.patch.xz.b64
COPY .jarvis-overlay/phase5.patch.xz.b64.part-* /tmp/phase5/
COPY .jarvis-overlay/phase5-hotfix.patch /tmp/phase5-hotfix.patch
COPY .jarvis-overlay/phase6.patch.xz.b64.part-* /tmp/phase6/
COPY .jarvis-overlay/phase7.patch.xz.b64.part-* /tmp/phase7/
COPY .jarvis-overlay/phase8.patch.xz.b64.part-* /tmp/phase8/
COPY .jarvis-overlay/phase9.patch.xz.b64.part-* /tmp/phase9/
COPY .jarvis-overlay/phase10.patch.xz.b64.part-* /tmp/phase10/
COPY .jarvis-overlay/phase11.patch.xz.b64.part-* /tmp/phase11/
COPY .jarvis-overlay/phase12.patch.xz.b64.part-* /tmp/phase12/
COPY .jarvis-overlay/phase13.patch.xz.b64.part-* /tmp/phase13/
COPY .jarvis-overlay/phase14.patch.xz.b64.part-* /tmp/phase14/
COPY .jarvis-overlay/phase15.patch.xz.b64.part-* /tmp/phase15/
COPY .jarvis-overlay/phase16.patch.xz.b64.part-* /tmp/phase16/
COPY .jarvis-overlay/phase17.patch.xz.b64.part-* /tmp/phase17/
COPY .jarvis-overlay/phase18.patch.xz.b64.part-* /tmp/phase18/
COPY .jarvis-overlay/phase19.patch.xz.b64.part-* /tmp/phase19/
COPY .jarvis-overlay/phase20.patch.xz.b64.part-* /tmp/phase20/
COPY .jarvis-overlay/phase21.patch.xz.b64 /tmp/phase21.patch.xz.b64
COPY .jarvis-overlay/phase21-hotfix.patch /tmp/phase21-hotfix.patch
COPY .jarvis-overlay/phase22.patch.xz.b64 /tmp/phase22.patch.xz.b64
COPY .jarvis-overlay/phase23.patch.xz.b64.part-* /tmp/phase23/
COPY .jarvis-overlay/phase23-hotfix.patch /tmp/phase23-hotfix.patch
COPY .jarvis-overlay/phase25-wake.patch.xz.b64.part-* /tmp/phase25-wake/
COPY .jarvis-overlay/phase25-voice-profile.patch /tmp/phase25-voice-profile.patch
COPY .jarvis-overlay/phase26-voice-stability.patch.xz.b64 /tmp/phase26-voice-stability.patch.xz.b64
COPY .jarvis-overlay/phase27-voice-quality.patch.xz.b64 /tmp/phase27-voice-quality.patch.xz.b64
COPY .jarvis-overlay/phase28-mini-chat-core.patch.xz.b64.part-* /tmp/phase28-mini-chat-core/
COPY .jarvis-overlay/phase29-mini-chat.patch.xz.b64 /tmp/phase29-mini-chat.patch.xz.b64
COPY .jarvis-overlay/phase30-response-fallback.patch.xz.b64 /tmp/phase30-response-fallback.patch.xz.b64
COPY .jarvis-overlay/phase31-sessions-memory.patch.xz.b64 /tmp/phase31-sessions-memory.patch.xz.b64
COPY .jarvis-overlay/phase32-response-contract.patch.xz.b64 /tmp/phase32-response-contract.patch.xz.b64
COPY .jarvis-overlay/phase33-diagnostics.patch.xz.b64 /tmp/phase33-diagnostics.patch.xz.b64
# Phase 34 retest includes the corrected Kotlin client and restored Phase 32 regressions.
COPY .jarvis-overlay/phase34-session-sync.patch.xz.b64 /tmp/phase34-session-sync.patch.xz.b64
# Phase 35 Android form strings and EditText flags were corrected after Kotlin CI feedback.
COPY .jarvis-overlay/phase35-project-memory.patch.xz.b64 /tmp/phase35-project-memory.patch.xz.b64
COPY .jarvis-overlay/phase35-android-hotfix.patch.xz.b64 /tmp/phase35-android-hotfix.patch.xz.b64
# Phase 36 rotates the virtual display and applies bounded capture cadence.
# Phase 36 patch uses a/app and b/app headers for the workflow's -p1 strip level.
COPY .jarvis-overlay/phase36-capture-resilience.patch.xz.b64 /tmp/phase36-capture-resilience.patch.xz.b64
COPY .jarvis-overlay/phase37-research-ledger.patch.xz.b64 /tmp/phase37-research-ledger.patch.xz.b64
COPY .jarvis-overlay/phase38-task-graph.patch.xz.b64 /tmp/phase38-task-graph.patch.xz.b64
COPY .jarvis-overlay/phase39-code-forge.patch.xz.b64 /tmp/phase39-code-forge.patch.xz.b64
COPY .jarvis-overlay/phase40-44-finalization.patch.xz.b64.part-* /tmp/phase40-44/
COPY .jarvis-overlay/phase40-44-runner-env-hotfix.patch.xz.b64 /tmp/phase40-44-runner-env-hotfix.patch.xz.b64
COPY .jarvis-overlay/phase45-research.patch.xz.b64 /tmp/phase45-research.patch.xz.b64
COPY .jarvis-overlay/phase46-corrected.part-* /tmp/phase46/
COPY .jarvis-overlay/phase47-claims.part-* /tmp/phase47/
COPY .jarvis-overlay/phase48-authorized-tools.patch.xz.b64 /tmp/phase48-authorized-tools.patch.xz.b64
COPY .jarvis-overlay/phase49-supervised-tool-execution.patch.xz.b64 /tmp/phase49-supervised-tool-execution.patch.xz.b64
COPY .jarvis-overlay/phase49-hardening.patch.xz.b64 /tmp/phase49-hardening.patch.xz.b64
COPY .jarvis-overlay/phase50-supervised-tool-workflows.patch.xz.b64.part-* /tmp/phase50/
COPY .jarvis-overlay/phase51-core-endpoint-live-provider.patch.xz.b64.part-* /tmp/phase51/
COPY .jarvis-overlay/phase52-master-intent-orchestrator.patch.xz.b64.part-* /tmp/phase52/
COPY .jarvis-overlay/phase52-android-command-center-hotfix.patch /tmp/phase52-hotfix.patch
COPY .jarvis-overlay/phase53-brain-observability.patch.xz.b64 /tmp/phase53-brain-observability.patch.xz.b64
COPY .jarvis-overlay/phase54/ /opt/jarvis/.jarvis-overlay/phase54/
COPY .jarvis-overlay/phase55/ /opt/jarvis/.jarvis-overlay/phase55/
COPY .jarvis-overlay/phase56/ /opt/jarvis/.jarvis-overlay/phase56/
COPY .jarvis-overlay/phase57-integrated-server.patch.xz /tmp/phase57-integrated-server.patch.xz
COPY .jarvis-overlay/phase59-command-center-engine.patch.xz.b64.part-* /tmp/phase59-patch-parts/
COPY .jarvis-overlay/phase60-mobile-command-center.patch.gz.b64 /tmp/phase60-mobile-command-center.patch.gz.b64
COPY .jarvis-overlay/phase66-runtime-catalog-provider-status.patch.gz.b64 /tmp/phase66-runtime-catalog-provider-status.patch.gz.b64
COPY .jarvis-overlay/phase67-native-capability-browser.patch.gz.b64 /tmp/phase67-native-capability-browser.patch.gz.b64
COPY .jarvis-overlay/phase68-domain-filtered-capability-catalog.patch.gz.b64 /tmp/phase68-domain-filtered-capability-catalog.patch.gz.b64
COPY .jarvis-overlay/phase69-capability-facet-and-id-search.patch.gz.b64 /tmp/phase69-capability-facet-and-id-search.patch.gz.b64
COPY .jarvis-overlay/phase70-provider-lab-secure-controls.patch.gz.b64 /tmp/phase70-provider-lab-secure-controls.patch.gz.b64
COPY .jarvis-overlay/phase71-device-permission-center.patch.gz.b64 /tmp/phase71-device-permission-center.patch.gz.b64
COPY .jarvis-overlay/phase72-android-settings-launchpad.patch.gz.b64 /tmp/phase72-android-settings-launchpad.patch.gz.b64
COPY .jarvis-overlay/phase73-known-app-launcher.patch.gz.b64 /tmp/phase73-known-app-launcher.patch.gz.b64
COPY .jarvis-overlay/phase74-encrypted-device-action-audit.patch.gz.b64 /tmp/phase74-encrypted-device-action-audit.patch.gz.b64
COPY .jarvis-overlay/phase75-device-health-observatory.patch.gz.b64 /tmp/phase75-device-health-observatory.patch.gz.b64
COPY .jarvis-overlay/phase76-provider-profiles/part-*.txt /tmp/phase76-provider-profiles/
COPY .jarvis-overlay/phase77-provider-model-catalog/part-*.txt /tmp/phase77-provider-model-catalog/
COPY .jarvis-overlay/phase78-candidate-model-readiness/part-*.txt /tmp/phase78-candidate-model-readiness/
COPY .jarvis-overlay/phase79-provider-health-history/part-*.txt /tmp/phase79-provider-health-history/
COPY .jarvis-overlay/phase79-runner-proc-race.patch /tmp/phase79-runner-proc-race.patch

RUN set -eux; \
    mkdir -p /opt/jarvis/source/JARVIS-GENESIS/server/tests /tmp/phase40-44 /tmp/phase45 /tmp/phase46 /tmp/phase47 /tmp/phase50 /tmp/phase51 /tmp/phase52 /tmp/phase76-provider-profiles /tmp/phase77-provider-model-catalog /tmp/phase78-candidate-model-readiness /tmp/phase79-provider-health-history; \
    cat /tmp/jarvis-payload/part-*.b64 | base64 -d > /tmp/jarvis-source.tar.xz; \
    tar -xJf /tmp/jarvis-source.tar.xz -C /opt/jarvis/source; \
    xz -dc /tmp/updates.patch.xz | patch -p4 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase3.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase4.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase5/phase5.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch < /tmp/phase5-hotfix.patch; \
    cat /tmp/phase6/phase6.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase7/phase7.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase8/phase8.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase9/phase9.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase10/phase10.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase11/phase11.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase12/phase12.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase13/phase13.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase14/phase14.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase15/phase15.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase16/phase16.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase17/phase17.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase18/phase18.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase19/phase19.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase20/phase20.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase21.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch < /tmp/phase21-hotfix.patch; \
    base64 -d /tmp/phase22.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase23/phase23.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch < /tmp/phase23-hotfix.patch; \
    cat /tmp/phase25-wake/phase25-wake.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch < /tmp/phase25-voice-profile.patch; \
    base64 -d /tmp/phase26-voice-stability.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase27-voice-quality.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase28-mini-chat-core/phase28-mini-chat-core.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase29-mini-chat.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase30-response-fallback.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase31-sessions-memory.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase32-response-contract.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase33-diagnostics.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase34-session-sync.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase35-project-memory.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase35-android-hotfix.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase36-capture-resilience.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase37-research-ledger.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase38-task-graph.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase39-code-forge.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase40-44/phase40-44-finalization.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase40-44-runner-env-hotfix.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase45-research.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase46/phase46-corrected.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase47/phase47-claims.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase48-authorized-tools.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase49-supervised-tool-execution.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase49-hardening.patch.xz.b64 | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase50/phase50-supervised-tool-workflows.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase51/phase51-core-endpoint-live-provider.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase52/phase52-master-intent-orchestrator.patch.xz.b64.part-* | base64 -d | xz -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch < /tmp/phase52-hotfix.patch; \
    base64 -d /tmp/phase53-brain-observability.patch.xz.b64 > /tmp/phase53-brain-observability.patch.xz; \
    echo '0e97a72455cb6ce4f7a644529d9e931f19cb772d01be43f26ee5298aad12c68e  /tmp/phase53-brain-observability.patch.xz' | sha256sum -c -; \
    xz -dc /tmp/phase53-brain-observability.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cd /opt/jarvis && JARVIS_SERVER_ONLY=1 python3 .jarvis-overlay/phase54/apply_phase54.py && JARVIS_SERVER_ONLY=1 python3 .jarvis-overlay/phase55/apply_phase55.py && JARVIS_SERVER_ONLY=1 python3 .jarvis-overlay/phase56/apply_phase56.py; \
    echo 'af7753be3889ffbd122a1aa4d8f4a890633b9e4953d7e6ee56ecbcded7a583c7  /tmp/phase57-integrated-server.patch.xz' | sha256sum -c -; \
    xz -dc /tmp/phase57-integrated-server.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase59-patch-parts/phase59-command-center-engine.patch.xz.b64.part-* | base64 -d > /tmp/phase59-command-center-engine.patch.xz; \
    echo 'c7f07d299229c709de75903bdfb3926d8f4ff7531eaff85b4b25acc6608dec38  /tmp/phase59-command-center-engine.patch.xz' | sha256sum -c -; \
    xz -dc /tmp/phase59-command-center-engine.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase60-mobile-command-center.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase66-runtime-catalog-provider-status.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase67-native-capability-browser.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase68-domain-filtered-capability-catalog.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase69-capability-facet-and-id-search.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase70-provider-lab-secure-controls.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase71-device-permission-center.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase72-android-settings-launchpad.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase73-known-app-launcher.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase74-encrypted-device-action-audit.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    base64 -d /tmp/phase75-device-health-observatory.patch.gz.b64 | gzip -dc | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase76-provider-profiles/part-*.txt > /tmp/phase76-encrypted-provider-profiles.patch.gz.b64; \
    base64 -d /tmp/phase76-encrypted-provider-profiles.patch.gz.b64 > /tmp/phase76-encrypted-provider-profiles.patch.gz; \
    echo '1387f88c58820654a7e07f91330f5b9431093f6cbefd29f9546a1de65928b0b8  /tmp/phase76-encrypted-provider-profiles.patch.gz' | sha256sum -c -; \
    gzip -t /tmp/phase76-encrypted-provider-profiles.patch.gz; \
    gzip -dc /tmp/phase76-encrypted-provider-profiles.patch.gz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase77-provider-model-catalog/part-*.txt > /tmp/phase77-provider-model-catalog.patch.gz.b64; \
    base64 -d /tmp/phase77-provider-model-catalog.patch.gz.b64 > /tmp/phase77-provider-model-catalog.patch.gz; \
    echo '540e4b5d8861af9a22f40f47bc11d0d2c0ce950174834d6f557750aeaaf39965  /tmp/phase77-provider-model-catalog.patch.gz' | sha256sum -c -; \
    gzip -t /tmp/phase77-provider-model-catalog.patch.gz; \
    gzip -dc /tmp/phase77-provider-model-catalog.patch.gz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase78-candidate-model-readiness/part-*.txt > /tmp/phase78-candidate-model-readiness.patch.gz.b64; \
    base64 -d /tmp/phase78-candidate-model-readiness.patch.gz.b64 > /tmp/phase78-candidate-model-readiness.patch.gz; \
    echo '67db953a5d7711b26efffac3dc7af40d88697b2cf80b6f8e1e33035c2b35866f  /tmp/phase78-candidate-model-readiness.patch.gz' | sha256sum -c -; \
    gzip -t /tmp/phase78-candidate-model-readiness.patch.gz; \
    gzip -dc /tmp/phase78-candidate-model-readiness.patch.gz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    cat /tmp/phase79-provider-health-history/part-*.txt > /tmp/phase79-provider-health-history.patch.gz.b64; \
    base64 -d /tmp/phase79-provider-health-history.patch.gz.b64 > /tmp/phase79-provider-health-history.patch.gz; \
    echo '93f6c19a77ce8a83fc009ece31b25e3e7d6cc9d4123dea1abf94c844e9b663f5  /tmp/phase79-provider-health-history.patch.gz' | sha256sum -c -; \
    gzip -t /tmp/phase79-provider-health-history.patch.gz; \
    gzip -dc /tmp/phase79-provider-health-history.patch.gz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch < /tmp/phase79-runner-proc-race.patch; \
    rm -rf /opt/jarvis/.jarvis-overlay; \
    cd /opt/jarvis/source/JARVIS-GENESIS/server; \
    rm -rf /tmp/jarvis-payload /tmp/phase5 /tmp/phase6 /tmp/phase7 /tmp/phase8 /tmp/phase9 /tmp/phase10 /tmp/phase11 /tmp/phase12 /tmp/phase13 /tmp/phase14 /tmp/phase15 /tmp/phase16 /tmp/phase17 /tmp/phase18 /tmp/phase19 /tmp/phase20 /tmp/phase5-hotfix.patch /tmp/updates.patch.xz /tmp/phase3.patch.xz.b64 /tmp/phase4.patch.xz.b64 /tmp/phase21.patch.xz.b64 /tmp/phase21-hotfix.patch /tmp/phase22.patch.xz.b64 /tmp/phase23 /tmp/phase23-hotfix.patch /tmp/phase25-wake /tmp/phase25-voice-profile.patch /tmp/phase26-voice-stability.patch.xz.b64 /tmp/phase27-voice-quality.patch.xz.b64 /tmp/phase28-mini-chat-core /tmp/phase31-sessions-memory.patch.xz.b64 /tmp/phase32-response-contract.patch.xz.b64 /tmp/phase33-diagnostics.patch.xz.b64 /tmp/phase34-session-sync.patch.xz.b64 /tmp/phase35-project-memory.patch.xz.b64 /tmp/phase35-android-hotfix.patch.xz.b64 /tmp/phase36-capture-resilience.patch.xz.b64 /tmp/phase37-research-ledger.patch.xz.b64 /tmp/phase38-task-graph.patch.xz.b64 /tmp/phase39-code-forge.patch.xz.b64 /tmp/phase40-44 /tmp/phase40-44-runner-env-hotfix.patch.xz.b64 /tmp/phase45 /tmp/phase46 /tmp/phase47 /tmp/phase48-authorized-tools.patch.xz.b64 /tmp/phase49-supervised-tool-execution.patch.xz.b64 /tmp/phase49-hardening.patch.xz.b64 /tmp/phase50 /tmp/phase51 /tmp/phase52 /tmp/phase52-hotfix.patch /tmp/phase59-patch-parts /tmp/phase59-command-center-engine.patch.xz /tmp/phase60-mobile-command-center.patch.gz.b64 /tmp/phase66-runtime-catalog-provider-status.patch.gz.b64 /tmp/phase67-native-capability-browser.patch.gz.b64 /tmp/phase68-domain-filtered-capability-catalog.patch.gz.b64 /tmp/phase69-capability-facet-and-id-search.patch.gz.b64 /tmp/phase70-provider-lab-secure-controls.patch.gz.b64 /tmp/phase71-device-permission-center.patch.gz.b64 /tmp/phase72-android-settings-launchpad.patch.gz.b64 /tmp/phase73-known-app-launcher.patch.gz.b64 /tmp/phase74-encrypted-device-action-audit.patch.gz.b64 /tmp/phase75-device-health-observatory.patch.gz.b64 /tmp/phase76-provider-profiles /tmp/phase77-provider-model-catalog /tmp/phase78-candidate-model-readiness /tmp/phase79-provider-health-history /tmp/phase76-encrypted-provider-profiles.patch.gz.b64 /tmp/phase76-encrypted-provider-profiles.patch.gz /tmp/phase77-provider-model-catalog.patch.gz.b64 /tmp/phase77-provider-model-catalog.patch.gz /tmp/phase78-candidate-model-readiness.patch.gz.b64 /tmp/phase78-candidate-model-readiness.patch.gz /tmp/phase79-provider-health-history.patch.gz.b64 /tmp/phase79-provider-health-history.patch.gz /tmp/phase79-runner-proc-race.patch /tmp/jarvis-source.tar.xz

WORKDIR /opt/jarvis/source/JARVIS-GENESIS/server

RUN pip3 install --break-system-packages --no-cache-dir -r requirements.txt \
    && chmod +x start.sh \
    && mkdir -p /mnt/frs-data/jarvis

ENV JARVIS_DATA_DIR=/mnt/frs-data/jarvis \
    OLLAMA_URL=http://127.0.0.1:11434 \
    OLLAMA_MODEL=qwen2.5:0.5b \
    OLLAMA_NUM_PARALLEL=1 \
    OLLAMA_MAX_LOADED_MODELS=1 \
    JARVIS_MODEL_CONTEXT_WINDOW=4096 \
    JARVIS_MAX_CONTEXT_MESSAGES=16 \
    JARVIS_MAX_CONTEXT_CHARS=16000 \
    JARVIS_MAX_MEMORY_CONTEXT_CHARS=4000 \
    JARVIS_MODEL_TIMEOUT_SECONDS=300 \
    JARVIS_FAST_TIMEOUT_SECONDS=30 \
    JARVIS_DEEP_TIMEOUT_SECONDS=300 \
    JARVIS_FAST_QUEUE_TIMEOUT_SECONDS=12 \
    JARVIS_DEEP_QUEUE_TIMEOUT_SECONDS=30 \
    JARVIS_FAST_MAX_TOKENS=128 \
    JARVIS_DEEP_MAX_TOKENS=768 \
    JARVIS_FAST_CONTEXT_WINDOW=2048

EXPOSE 8000

ENTRYPOINT ["/bin/bash"]
CMD ["/opt/jarvis/source/JARVIS-GENESIS/server/start.sh"]


# Phase 82 — migrate the retired TurboRouter integration to TrustedRouter.
COPY .jarvis-overlay/phase82-trustedrouter-migration.patch.xz.b64 /tmp/phase82-trustedrouter-migration.patch.xz.b64
RUN set -eux; \
    base64 -d /tmp/phase82-trustedrouter-migration.patch.xz.b64 > /tmp/phase82-trustedrouter-migration.patch.xz; \
    echo 'd818f272ec411292c872d89e6bbeaeab48fae3a8d8c64e84a620e77f5d4c8e75  /tmp/phase82-trustedrouter-migration.patch.xz' | sha256sum -c -; \
    xz -t /tmp/phase82-trustedrouter-migration.patch.xz; \
    xz -dc /tmp/phase82-trustedrouter-migration.patch.xz | patch --dry-run -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    xz -dc /tmp/phase82-trustedrouter-migration.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    rm -f /tmp/phase82-trustedrouter-migration.patch.xz /tmp/phase82-trustedrouter-migration.patch.xz.b64


# Phase 83 — 18,000 quality-improvement objectives, Reactor HUD and voice identity.
COPY .jarvis-overlay/phase83-quality-improvements.patch.xz.b64.part-* /tmp/phase83-parts/
RUN set -eux; \
    python3 -c 'from pathlib import Path; import re; root=Path("/opt/jarvis/source/JARVIS-GENESIS"); gp=root/"app/build.gradle.kts"; mp=root/"app/src/main/AndroidManifest.xml"; g=gp.read_text(); m=mp.read_text(); q=chr(34); g,a=re.subn(r"(?m)^(\s*versionCode\s*=\s*)\d+",r"\g<1>66",g); g,b=re.subn(r"(?m)^(\s*versionName\s*=\s*)"+q+r"[0-9]+\.[0-9]+\.[0-9]+"+q,r"\g<1>"+q+"4.20.0"+q,g); m,c=re.subn(r"android:label="+q+r"JARVIS GENESIS [^"+q+r"]+"+q,"android:label="+q+"JARVIS GENESIS 4.20.0"+q,m); assert (a,b,c)==(1,1,1),(a,b,c); gp.write_text(g); mp.write_text(m)'; \
    grep -Fq 'versionCode = 66' /opt/jarvis/source/JARVIS-GENESIS/app/build.gradle.kts; \
    grep -Fq 'versionName = "4.20.0"' /opt/jarvis/source/JARVIS-GENESIS/app/build.gradle.kts; \
    cat /tmp/phase83-parts/phase83-quality-improvements.patch.xz.b64.part-* > /tmp/phase83-quality-improvements.patch.xz.b64; \
    base64 -d /tmp/phase83-quality-improvements.patch.xz.b64 > /tmp/phase83-quality-improvements.patch.xz; \
    echo '75ef60f95c7ebc6d4038c6de1aaba85a3529500dc9cab332116ab1d6834e7f96  /tmp/phase83-quality-improvements.patch.xz' | sha256sum -c -; \
    xz -t /tmp/phase83-quality-improvements.patch.xz; \
    xz -dc /tmp/phase83-quality-improvements.patch.xz | patch --dry-run -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    xz -dc /tmp/phase83-quality-improvements.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    rm -rf /tmp/phase83-parts /tmp/phase83-quality-improvements.patch.xz.b64 /tmp/phase83-quality-improvements.patch.xz


# Phase 84 — deterministic response integrity and privacy-safe quality telemetry.
COPY .jarvis-overlay/phase84-response-integrity.patch.xz.b64.part-* /tmp/phase84-parts/
RUN set -eux; \
    cat /tmp/phase84-parts/phase84-response-integrity.patch.xz.b64.part-* > /tmp/phase84-response-integrity.patch.xz.b64; \
    base64 -d /tmp/phase84-response-integrity.patch.xz.b64 > /tmp/phase84-response-integrity.patch.xz; \
    echo 'b3fe6fc357f4492fc82ce667d913d38116e4812d6100488c28d61d24cc612276  /tmp/phase84-response-integrity.patch.xz' | sha256sum -c -; \
    xz -t /tmp/phase84-response-integrity.patch.xz; \
    xz -dc /tmp/phase84-response-integrity.patch.xz | patch --dry-run -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    xz -dc /tmp/phase84-response-integrity.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    rm -rf /tmp/phase84-parts /tmp/phase84-response-integrity.patch.xz.b64 /tmp/phase84-response-integrity.patch.xz


# Phase 85 — show response presentation integrity in the Control Center.
COPY .jarvis-overlay/phase85-integrity-hud.patch.xz.b64 /tmp/phase85-integrity-hud.patch.xz.b64
RUN set -eux; \
    base64 -d /tmp/phase85-integrity-hud.patch.xz.b64 > /tmp/phase85-integrity-hud.patch.xz; \
    echo 'c331ce2a2081da6fe3bdfa2c87944f05ce3f0524384453cfab6a4f4308257d9d  /tmp/phase85-integrity-hud.patch.xz' | sha256sum -c -; \
    xz -t /tmp/phase85-integrity-hud.patch.xz; \
    xz -dc /tmp/phase85-integrity-hud.patch.xz | patch --dry-run -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    xz -dc /tmp/phase85-integrity-hud.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    rm -f /tmp/phase85-integrity-hud.patch.xz.b64 /tmp/phase85-integrity-hud.patch.xz

# Phase 86 — OpenRouter preset and provider attribution.
COPY .jarvis-overlay/phase86-openrouter.patch.xz.b64 /tmp/phase86-openrouter.patch.xz.b64
RUN set -eux; \
    base64 -d /tmp/phase86-openrouter.patch.xz.b64 > /tmp/phase86-openrouter.patch.xz; \
    echo '4b49172d533a8725e2c8241d24c83576a1625bd33280d38b9a0fcd59555f4090  /tmp/phase86-openrouter.patch.xz' | sha256sum -c -; \
    xz -t /tmp/phase86-openrouter.patch.xz; \
    xz -dc /tmp/phase86-openrouter.patch.xz | patch --dry-run -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    xz -dc /tmp/phase86-openrouter.patch.xz | patch -p1 -d /opt/jarvis/source/JARVIS-GENESIS --batch; \
    rm -f /tmp/phase86-openrouter.patch.xz.b64 /tmp/phase86-openrouter.patch.xz
