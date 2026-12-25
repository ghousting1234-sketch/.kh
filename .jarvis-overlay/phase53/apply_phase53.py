from pathlib import Path
import os
import shutil

root = Path("source/JARVIS-GENESIS")
for relative in (
    "server/app/neural/privacy.py",
    "server/tests/test_privacy_routing.py",
):
    source = Path(".jarvis-overlay/phase53") / relative
    destination = root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
core_path = root / "server/app/neural/core.py"
core = core_path.read_text(encoding="utf-8")
import_anchor = "from .adaptive import WorkloadProfile, classify_workload\n"
if import_anchor not in core:
    raise SystemExit("Phase 53: NeuralCore import anchor not found")
if "from .privacy import select_text_provider" not in core:
    core = core.replace(import_anchor, import_anchor + "from .privacy import select_text_provider\n", 1)
call = "selected_provider = self._provider_for_screen(screen_image)"
if core.count(call) != 2:
    raise SystemExit("Phase 53: expected exactly two inference provider-selection call sites")
core = core.replace(call, "selected_provider = self._provider_for_request(user_text, screen_image)")
method_anchor = "    def _provider_for_screen(self, screen_image: str | None) -> ModelProvider:\n"
if method_anchor not in core:
    raise SystemExit("Phase 53: provider method anchor not found")
method = (
    "    def _provider_for_request(self, user_text: str, screen_image: str | None) -> ModelProvider:\n"
    "        \"\"\"Route explicit sensitive text locally before any remote generation.\"\"\"\n"
    "        if screen_image:\n"
    "            return self._provider_for_screen(screen_image)\n"
    "        return select_text_provider(self.provider, user_text)\n\n"
)
core = core.replace(method_anchor, method + method_anchor, 1)
core_path.write_text(core, encoding="utf-8")

if os.environ.get("JARVIS_SERVER_ONLY") != "1":
    reactor_path = root / "app/src/main/java/com/jarvis/genesis/ReactorView.kt"
    reactor = reactor_path.read_text(encoding="utf-8")
    needle = "        // Segmented circular HUD and tick marks.\n        paint.style = Paint.Style.STROKE\n"
    replacement = """        // Inner concentric HUD rings with a slow scan sweep.
            paint.style = Paint.Style.STROKE
            paint.strokeWidth = dp(0.8f)
            paint.color = withAlpha(accent, 52)
            canvas.drawCircle(cx, cy, radius * 0.78f, paint)
            canvas.drawCircle(cx, cy, radius * 0.91f, paint)
            canvas.save()
            canvas.rotate(-time * 34f * speed, cx, cy)
            paint.strokeWidth = dp(2.4f)
            paint.color = withAlpha(accent, 205)
            canvas.drawArc(cx - radius * 1.08f, cy - radius * 1.08f,
                cx + radius * 1.08f, cy + radius * 1.08f, -42f, 64f, false, paint)
            paint.strokeWidth = dp(1.1f)
            paint.color = withAlpha(accent, 95)
            canvas.drawArc(cx - radius * 0.98f, cy - radius * 0.98f,
                cx + radius * 0.98f, cy + radius * 0.98f, 145f, 48f, false, paint)
            canvas.restore()
    
            // Segmented circular HUD and tick marks.
            paint.style = Paint.Style.STROKE
    """
    if needle not in reactor:
        raise SystemExit("Phase 53: reactor HUD insertion anchor not found")
    reactor = reactor.replace(needle, replacement, 1)
    needle2 = "        // Reactor core with a bright centre and a rotating arc.\n        val coreRadius = radius * 0.43f * pulse\n"
    replacement2 = """        // Four telemetry nodes and fine radial guides.
            paint.style = Paint.Style.STROKE
            paint.strokeWidth = dp(0.7f)
            paint.color = withAlpha(accent, 70)
            for (index in 0 until 4) {
                val angle = Math.toRadians(index * 90.0 - 45.0)
                val inner = radius * 1.12f
                val outerNode = radius * 1.27f
                val x1 = cx + inner * cos(angle).toFloat()
                val y1 = cy + inner * sin(angle).toFloat()
                val x2 = cx + outerNode * cos(angle).toFloat()
                val y2 = cy + outerNode * sin(angle).toFloat()
                canvas.drawLine(x1, y1, x2, y2, paint)
                paint.style = Paint.Style.FILL
                paint.color = withAlpha(accent, if (generating) 220 else 130)
                canvas.drawCircle(x2, y2, dp(if (generating) 2.8f else 2f), paint)
                paint.style = Paint.Style.STROKE
                paint.color = withAlpha(accent, 70)
            }
    
            // Reactor core with a bright centre and a rotating arc.
            val coreRadius = radius * 0.43f * pulse
    """
    if needle2 not in reactor:
        raise SystemExit("Phase 53: reactor core insertion anchor not found")
    reactor_path.write_text(reactor.replace(needle2, replacement2, 1), encoding="utf-8")
    
    gradle_path = root / "app/build.gradle.kts"
    gradle = gradle_path.read_text(encoding="utf-8")
    if 'versionCode = 58' not in gradle or 'versionName = "4.12.0"' not in gradle:
        raise SystemExit("Phase 53: Android version anchor mismatch")
    gradle_path.write_text(gradle.replace("versionCode = 58", "versionCode = 59", 1).replace('versionName = "4.12.0"', 'versionName = "4.13.0"', 1), encoding="utf-8")
    
print("Phase 53 source overlay applied")
