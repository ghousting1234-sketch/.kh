from __future__ import annotations

import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOT_SOURCE = (ROOT / "bot.py").read_text(encoding="utf-8")
SHIELD_SOURCE = (ROOT / "frs_shield.py").read_text(encoding="utf-8")
WEB_SOURCE = (ROOT / "frs_web.py").read_text(encoding="utf-8")
STUDIO_SOURCE = (ROOT / "myx-studio.html").read_text(encoding="utf-8")
BOT_TREE = ast.parse(BOT_SOURCE)
SHIELD_TREE = ast.parse(SHIELD_SOURCE)


def find_class(tree: ast.AST, name: str) -> ast.ClassDef:
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    raise AssertionError(f"Classe não encontrada: {name}")


def command_names(cls: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for node in cls.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            func = decorator.func
            if isinstance(func, ast.Attribute) and func.attr == "command":
                for keyword in decorator.keywords:
                    if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
                        if isinstance(keyword.value.value, str):
                            names.add(keyword.value.value)
    return names


class MyxContracts(unittest.TestCase):
    def test_myx_ai_command_is_registered_on_the_cog(self) -> None:
        cog = find_class(BOT_TREE, "FRSCommands")
        self.assertIn("myx-ai", command_names(cog))
        self.assertTrue(any(isinstance(node, ast.AsyncFunctionDef) and node.name == "myx_ai" for node in cog.body))

    def test_myx_ai_prefix_alias_is_present(self) -> None:
        self.assertIn('"myx-ai": "myx"', BOT_SOURCE)

    def test_prefix_registration_runs_during_startup(self) -> None:
        self.assertIn("await register_prefix_commands()", BOT_SOURCE)

    def test_myx_ai_uses_local_tool_orchestration(self) -> None:
        self.assertIn("async def ask_myx(", BOT_SOURCE)
        self.assertIn("await ask_myx(messages, guild_id)", BOT_SOURCE)
        self.assertIn("MYX_TOOL_DEFINITIONS", BOT_SOURCE)
        self.assertIn("execute_myx_tool", BOT_SOURCE)

    def test_myx_personal_memory_command_is_registered(self) -> None:
        cog = find_class(BOT_TREE, "FRSCommands")
        self.assertIn("myx-memoria", command_names(cog))
        self.assertTrue(any(isinstance(node, ast.AsyncFunctionDef) and node.name == "myx_memory" for node in cog.body))

    def test_myx_memory_is_opt_in_and_persistent(self) -> None:
        self.assertIn("MYX_MEMORY_MESSAGES", BOT_SOURCE)
        self.assertIn("memory_module.append_exchange", BOT_SOURCE)
        self.assertIn("memory_module.clear_history", BOT_SOURCE)
        self.assertIn("myx_memory.ensure_schema()", BOT_SOURCE)

    def test_myx_runtime_context_is_injected(self) -> None:
        self.assertIn("build_myx_runtime_context(guild_id, memory_enabled)", BOT_SOURCE)
        self.assertIn("CONTEXTO REAL DA INSTÂNCIA MYX", BOT_SOURCE)

    def test_general_ai_channel_is_restricted_to_ghosty_ai(self) -> None:
        self.assertIn("def channel_is_myx_ai_authorized", BOT_SOURCE)
        self.assertIn("MYX_AI_CHANNEL_IDS", BOT_SOURCE)
        self.assertIn('"ghosty-ai"', BOT_SOURCE)

    def test_welcome_listener_and_sender_exist(self) -> None:
        shield = find_class(SHIELD_TREE, "FRSShield")
        methods = {node.name for node in shield.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertIn("send_welcome", methods)
        self.assertIn("on_member_join", methods)

    def test_welcome_intent_is_opt_in(self) -> None:
        self.assertIn("MYX_WELCOME_ENABLED", BOT_SOURCE)
        self.assertIn("intents.members", BOT_SOURCE)

    def test_web_root_matches_repository_layout(self) -> None:
        self.assertIn('WEB_ROOT = REPO_ROOT / "web"', WEB_SOURCE)
        self.assertIn("ROOT = WEB_ROOT if WEB_ROOT.is_dir() else REPO_ROOT", WEB_SOURCE)
        self.assertTrue((ROOT / "index.html").is_file())
        self.assertTrue((ROOT / "admin.html").is_file())
        self.assertTrue((ROOT / "frs-ui.css").is_file())
        self.assertTrue((ROOT / "frs-ui.js").is_file())

    def test_myx_command_studio_routes_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/myx", myx_command_center_page)', WEB_SOURCE)
        self.assertIn('app.router.add_get("/api/myx/dashboard", myx_dashboard)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/analyze", myx_analyze_code)', WEB_SOURCE)

    def test_myx_command_studio_uses_directorate_access_gate(self) -> None:
        self.assertIn("async def myx_command_center_page", WEB_SOURCE)
        self.assertIn("await _discord_member(request)", WEB_SOURCE)
        self.assertIn("next=%2Fmyx", WEB_SOURCE)

    def test_myx_code_studio_is_static_and_does_not_store_source(self) -> None:
        self.assertIn("analyze_source(language, source)", WEB_SOURCE)
        self.assertIn('"source_execution": False', WEB_SOURCE)
        self.assertIn('"source_persistence": False', WEB_SOURCE)
        self.assertIn("O código não é executado nem salvo.", STUDIO_SOURCE)
        self.assertIn("MYX COMMAND STUDIO", STUDIO_SOURCE)

    def test_control_plane_routes_and_schema_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/tasks", myx_list_tasks)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/tasks", myx_create_task)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/tasks/{task_id}/submit", myx_submit_task)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/tasks/{task_id}/decision", myx_decide_task)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/tasks/{task_id}/cancel", myx_cancel_task)', WEB_SOURCE)
        self.assertIn("myx_control_plane.ensure_schema()", WEB_SOURCE)

    def test_control_plane_never_enables_execution(self) -> None:
        source = (ROOT / "myx_control_plane.py").read_text(encoding="utf-8")
        self.assertIn('result["execution_enabled"] = False', source)
        self.assertNotIn("subprocess", source)
        self.assertNotIn("os.system(", source)

    def test_control_plane_board_is_in_the_studio(self) -> None:
        self.assertIn('id="task-control"', STUDIO_SOURCE)
        self.assertIn('id="task-form"', STUDIO_SOURCE)
        self.assertIn('id="task-list"', STUDIO_SOURCE)
        self.assertIn("/api/myx/tasks", STUDIO_SOURCE)

    def test_agent_orchestrator_routes_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/agents", myx_list_agents)', WEB_SOURCE)
        self.assertIn('app.router.add_get("/api/myx/agents/runs", myx_agent_history)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/agents/run", myx_run_agent)', WEB_SOURCE)
        self.assertIn('app.router.add_delete("/api/myx/agents/runs/{run_id}", myx_delete_agent_run)', WEB_SOURCE)
        self.assertIn("myx_agents.ensure_schema()", WEB_SOURCE)

    def test_agent_orchestrator_has_isolated_consultive_workspaces(self) -> None:
        source = (ROOT / "myx_agents.py").read_text(encoding="utf-8")
        self.assertIn('"tools": []', source)
        self.assertIn('"memory_isolated": True', source)
        self.assertIn('"execution_enabled": False', source)
        self.assertIn("WHERE guild_id=? AND owner_id=?", source)
        self.assertNotIn("subprocess", source)
        self.assertNotIn("os.system(", source)

    def test_agent_workspace_is_present_in_studio(self) -> None:
        self.assertIn('id="agent-orchestrator"', STUDIO_SOURCE)
        self.assertIn('id="agent-form"', STUDIO_SOURCE)
        self.assertIn("/api/myx/agents/run", STUDIO_SOURCE)
        self.assertIn("/api/myx/agents/runs", STUDIO_SOURCE)

    def test_agent_orchestrator_routes_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/agents", myx_list_agents)', WEB_SOURCE)
        self.assertIn('app.router.add_get("/api/myx/agents/runs", myx_agent_history)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/agents/run", myx_run_agent)', WEB_SOURCE)
        self.assertIn('app.router.add_delete("/api/myx/agents/runs/{run_id}", myx_delete_agent_run)', WEB_SOURCE)
        self.assertIn("myx_agents.ensure_schema()", WEB_SOURCE)

    def test_agent_orchestrator_has_isolated_consultive_workspaces(self) -> None:
        source = (ROOT / "myx_agents.py").read_text(encoding="utf-8")
        self.assertIn('"tools": []', source)
        self.assertIn('"memory_isolated": True', source)
        self.assertIn('"execution_enabled": False', source)
        self.assertIn("WHERE guild_id=? AND owner_id=?", source)
        self.assertNotIn("subprocess", source)
        self.assertNotIn("os.system(", source)

    def test_agent_workspace_is_present_in_studio(self) -> None:
        self.assertIn('id="agent-orchestrator"', STUDIO_SOURCE)
        self.assertIn('id="agent-form"', STUDIO_SOURCE)
        self.assertIn("/api/myx/agents/run", STUDIO_SOURCE)
        self.assertIn("/api/myx/agents/runs", STUDIO_SOURCE)

    def test_integrations_routes_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/integrations", myx_integrations_status)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/integrations/check", myx_check_integration)', WEB_SOURCE)
        self.assertIn("myx_integrations.ensure_schema()", WEB_SOURCE)

    def test_integrations_do_not_expose_secret_values_or_write_capabilities(self) -> None:
        source = (ROOT / "myx_integrations.py").read_text(encoding="utf-8")
        self.assertIn('"write_operations": False', source)
        self.assertIn('os.getenv("MYX_GITHUB_TOKEN"', source)
        self.assertIn('os.getenv("MYX_RAILWAY_API_TOKEN"', source)
        self.assertNotIn("Authorization.*return", source)
        self.assertNotIn("PATCH", source)
        self.assertNotIn("DELETE", source)

    def test_integrations_panel_is_part_of_unified_studio(self) -> None:
        self.assertIn('id="integrations"', STUDIO_SOURCE)
        self.assertIn("/api/myx/integrations/check", STUDIO_SOURCE)
        self.assertIn("Credenciais ficam exclusivamente nas variáveis secretas", STUDIO_SOURCE)

    def test_observability_endpoint_and_trace_middleware_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/observability", myx_observability_overview)', WEB_SOURCE)
        self.assertIn('request["myx_trace_id"] = secrets.token_hex(16)', WEB_SOURCE)
        self.assertIn('X-MYX-Trace-ID', WEB_SOURCE)
        self.assertIn("myx_observability.ensure_schema()", WEB_SOURCE)

    def test_observability_dashboard_does_not_render_private_prompt_or_output(self) -> None:
        self.assertIn('id="observability"', STUDIO_SOURCE)
        self.assertIn("/api/myx/observability", STUDIO_SOURCE)
        source = (ROOT / "myx_observability.py").read_text(encoding="utf-8")
        self.assertNotIn("instruction", source)
        self.assertNotIn("output", source)
        self.assertIn("credential_values_exposed", source)

    def test_agent_trace_id_is_stored_and_returned(self) -> None:
        source = (ROOT / "myx_agents.py").read_text(encoding="utf-8")
        self.assertIn("trace_id TEXT NOT NULL DEFAULT", source)
        self.assertIn('"trace_id": trace', source)
        self.assertIn("observability.record_event", source)

    def test_unified_workspace_routes_are_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/workspace/preferences", myx_workspace_preferences)', WEB_SOURCE)
        self.assertIn('app.router.add_put("/api/myx/workspace/preferences", myx_save_workspace_preferences)', WEB_SOURCE)
        self.assertIn('app.router.add_post("/api/myx/workspace/chat", myx_workspace_chat)', WEB_SOURCE)
        self.assertIn("myx_workspace.ensure_schema()", WEB_SOURCE)

    def test_unified_workspace_chat_is_opt_in_persistent_and_has_no_tools(self) -> None:
        source = (ROOT / "myx_workspace.py").read_text(encoding="utf-8")
        self.assertIn('"persisted": persisted', source)
        self.assertIn('"memory_enabled": memory_enabled', source)
        self.assertIn("myx_memory.append_exchange", source)
        self.assertIn("myx_memory.is_enabled", source)
        self.assertIn('"tools_enabled": False', source)
        self.assertIn("CHAT_RATE_LIMIT", source)
        self.assertNotIn("CREATE TABLE IF NOT EXISTS myx_workspace_chat", source)
        self.assertNotIn("localStorage", STUDIO_SOURCE)
        self.assertNotIn("sessionStorage", STUDIO_SOURCE)

    def test_workspace_memory_endpoints_are_owner_scoped_and_registered(self) -> None:
        self.assertIn('app.router.add_get("/api/myx/workspace/memory", myx_workspace_memory)', WEB_SOURCE)
        self.assertIn('app.router.add_put("/api/myx/workspace/memory", myx_workspace_memory_update)', WEB_SOURCE)
        self.assertIn('app.router.add_delete("/api/myx/workspace/memory", myx_workspace_memory_delete)', WEB_SOURCE)
        self.assertIn("myx_memory.forget_everything", WEB_SOURCE)
        self.assertIn("include_disabled=True", WEB_SOURCE)
        self.assertIn("id=\"myx-memory-enabled\"", STUDIO_SOURCE)
        self.assertIn("id=\"myx-memory-delete\"", STUDIO_SOURCE)

    def test_unified_workspace_preferences_and_chat_are_in_studio(self) -> None:
        self.assertIn('id="workspace-preferences"', STUDIO_SOURCE)
        self.assertIn('id="unified-chat"', STUDIO_SOURCE)
        self.assertIn('data-module="code-studio"', STUDIO_SOURCE)
        self.assertIn('data-module-nav="code-studio"', STUDIO_SOURCE)
        self.assertIn('id="unified-chat-clear"', STUDIO_SOURCE)
        self.assertIn("loadWorkspacePreferences()", STUDIO_SOURCE)
        self.assertIn("renderUnifiedChat()", STUDIO_SOURCE)

    def test_jarvis_roadmap_covers_26_through_30(self) -> None:
        for version in ("JARVIS 2.6", "JARVIS 2.7", "JARVIS 2.8", "JARVIS 2.9", "JARVIS 3.0"):
            self.assertIn(version, STUDIO_SOURCE)

    def test_general_assistant_prompt_exists(self) -> None:
        prompt = ROOT / "myx_system_prompt.txt"
        self.assertTrue(prompt.is_file())
        self.assertGreater(len(prompt.read_text(encoding="utf-8").strip()), 200)


if __name__ == "__main__":
    unittest.main()
