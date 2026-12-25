from pathlib import Path
import os
import shutil

root = Path("source/JARVIS-GENESIS")
for relative in (
    "server/app/neural/memory_ranker.py",
    "server/tests/test_memory_ranker.py",
):
    source = Path(".jarvis-overlay/phase54") / relative
    destination = root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)

core_path = root / "server/app/main.py"
core = core_path.read_text(encoding="utf-8")
anchor = "from app.neural.config import NeuralSettings\n"
if anchor not in core:
    raise SystemExit("Phase 54: NeuralSettings import anchor not found")
import_line = "from app.neural.memory_ranker import rank_memories\n"
if import_line not in core:
    core = core.replace(anchor, anchor + import_line, 1)

start = core.find("def relevant_memories(")
end = core.find("\n\ndef conversation_project_id(", start)
if start < 0 or end < 0:
    raise SystemExit("Phase 54: relevant_memories function anchors not found")
replacement = '''def relevant_memories(device_id: str, user_text: str, limit: int = 8, project_id: str | None = None) -> list[str]:
    """Retrieve device/project-scoped memories with local BM25-style ranking."""
    if project_id is not None:
        project_id = validate_project_identifier(project_id)
    with db() as con:
        if project_id is None:
            memory_rows = con.execute(
                "SELECT id,tag,kind,created_at,encrypted_body FROM memories "
                "WHERE device_id=? AND project_id IS NULL ORDER BY id DESC LIMIT 300",
                (device_id,),
            ).fetchall()
            chat_rows = con.execute(
                "SELECT m.id,NULL AS tag,'chat' AS kind,m.created_at,m.encrypted_body "
                "FROM messages m LEFT JOIN conversations c "
                "ON c.device_id=m.device_id AND c.session_id=m.session_id "
                "WHERE m.device_id=? AND m.role='user' AND c.project_id IS NULL "
                "ORDER BY m.id DESC LIMIT 200",
                (device_id,),
            ).fetchall()
        else:
            project = con.execute(
                "SELECT memory_enabled FROM projects WHERE device_id=? AND project_id=?",
                (device_id, project_id),
            ).fetchone()
            if project is None:
                raise HTTPException(status_code=404, detail="Projeto não encontrado neste dispositivo.")
            if project["memory_enabled"]:
                memory_rows = con.execute(
                    "SELECT id,tag,kind,created_at,encrypted_body FROM memories "
                    "WHERE device_id=? AND (project_id IS NULL OR project_id=?) ORDER BY id DESC LIMIT 300",
                    (device_id, project_id),
                ).fetchall()
                chat_rows = con.execute(
                    "SELECT m.id,NULL AS tag,'chat' AS kind,m.created_at,m.encrypted_body "
                    "FROM messages m JOIN conversations c "
                    "ON c.device_id=m.device_id AND c.session_id=m.session_id "
                    "WHERE m.device_id=? AND m.role='user' AND c.project_id=? "
                    "ORDER BY m.id DESC LIMIT 200",
                    (device_id, project_id),
                ).fetchall()
            else:
                memory_rows = con.execute(
                    "SELECT id,tag,kind,created_at,encrypted_body FROM memories "
                    "WHERE device_id=? AND project_id IS NULL ORDER BY id DESC LIMIT 300",
                    (device_id,),
                ).fetchall()
                chat_rows = []

    documents: list[dict[str, object]] = []
    for source, rows in (("memory", memory_rows), ("chat", chat_rows)):
        for row in rows:
            try:
                body = decrypt_text(row["encrypted_body"])
            except Exception:
                continue
            documents.append({
                "content": body,
                "source": source,
                "tag": row["tag"],
                "kind": row["kind"],
                "created_at": row["created_at"],
            })

    ranked = rank_memories(user_text, documents, limit=max(1, min(limit, 30)), now=int(time.time()))
    return [item.content[:1200] for item in ranked]
'''
core = core[:start] + replacement + core[end:]
core_path.write_text(core, encoding="utf-8")

if os.environ.get("JARVIS_SERVER_ONLY") != "1":
    gradle_path = root / "app/build.gradle.kts"
    gradle = gradle_path.read_text(encoding="utf-8")
    if "versionCode = 59" not in gradle or 'versionName = "4.13.0"' not in gradle:
        raise SystemExit("Phase 54: Android version anchor mismatch")
    gradle = gradle.replace("versionCode = 59", "versionCode = 60", 1)
    gradle = gradle.replace('versionName = "4.13.0"', 'versionName = "4.14.0"', 1)
    gradle_path.write_text(gradle, encoding="utf-8")
    
print("Phase 54 contextual memory overlay applied")
