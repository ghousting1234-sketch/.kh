from pathlib import Path
import os
import shutil

root = Path("source/JARVIS-GENESIS")
for relative in (
    "server/app/neural/context.py",
    "server/tests/test_context_retrieval.py",
):
    source = Path(".jarvis-overlay/phase56") / relative
    destination = root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)

if os.environ.get("JARVIS_SERVER_ONLY") != "1":
    gradle_path = root / "app/build.gradle.kts"
    gradle = gradle_path.read_text(encoding="utf-8")
    if "versionCode = 61" not in gradle or 'versionName = "4.15.0"' not in gradle:
        raise SystemExit("Phase 56: Android version anchor mismatch")
    gradle = gradle.replace("versionCode = 61", "versionCode = 62", 1)
    gradle = gradle.replace('versionName = "4.15.0"', 'versionName = "4.16.0"', 1)
    gradle_path.write_text(gradle, encoding="utf-8")
    
print("Phase 56 complete-turn context recall overlay applied")
