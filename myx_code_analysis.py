from __future__ import annotations

import ast
import re
from typing import Any

MAX_SOURCE_CHARS = 100_000

_SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b(?:DISCORD_TOKEN|(?:OPENAI|ANTHROPIC|GROQ|KAFOX|CLOUDFLARE)_API_KEY|"
        r"API_KEY|ACCESS_TOKEN|CLIENT_SECRET|SECRET_KEY|PASSWORD|SENHA)\b"
        r"\s*[:=]\s*['\"][^'\"]{8,}['\"]"
    ),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{16,}"),
    re.compile(r"(?<![A-Za-z0-9_-])(?:mfa\.[A-Za-z0-9_-]{50,}|[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{20,})(?![A-Za-z0-9_-])"),
)
_DYNAMIC_EXECUTION = re.compile(r"\b(?:eval|exec)\s*\(")
_JS_IMPORT = re.compile(
    r"(?m)^\s*(?:import\s+(?:.+?\s+from\s+)?|const\s+\w+\s*=\s*require\s*\()\s*['\"]([^'\"]+)['\"]"
)
_JS_FUNCTION = re.compile(
    r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(|"
    r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)"
)
_JS_CLASS = re.compile(r"\bclass\s+([A-Za-z_$][\w$]*)\b")
_TODO = re.compile(r"(?i)\b(?:TODO|FIXME|XXX)\b")


class _PythonMetrics(ast.NodeVisitor):
    def __init__(self) -> None:
        self.imports: set[str] = set()
        self.functions: list[dict[str, Any]] = []
        self.classes: list[dict[str, Any]] = []
        self.branches = 0
        self.dynamic_execution: list[int] = []

    def visit_Import(self, node: ast.Import) -> None:
        self.imports.update(alias.name.split(".", 1)[0] for alias in node.names)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            self.imports.add(node.module.split(".", 1)[0])
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.functions.append({"name": node.name, "line": node.lineno, "async": isinstance(node, ast.AsyncFunctionDef)})
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.functions.append({"name": node.name, "line": node.lineno, "async": True})
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.classes.append({"name": node.name, "line": node.lineno})
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        self.branches += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For | ast.AsyncFor) -> None:
        self.branches += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.branches += 1
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.branches += 1
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self.branches += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.branches += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.branches += max(0, len(node.values) - 1)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = ""
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            name = node.func.attr
        if name in {"eval", "exec"}:
            self.dynamic_execution.append(node.lineno)
        self.generic_visit(node)


def _secret_findings(source: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for pattern in _SECRET_PATTERNS:
        for match in pattern.finditer(source):
            line = source.count("\n", 0, match.start()) + 1
            key = (line, "possible-secret")
            if key in seen:
                continue
            seen.add(key)
            findings.append({
                "severity": "high",
                "code": "POSSIBLE_SECRET",
                "message": "Possível credencial escrita diretamente no código. Revogue se for real e use variável secreta.",
                "line": line,
            })
    return findings


def analyze_source(language: str, source: str) -> dict[str, Any]:
    """Analyze supplied source statically. Never executes, stores, or returns source text."""
    if not isinstance(source, str):
        raise ValueError("O código precisa ser enviado como texto.")
    if not source.strip():
        raise ValueError("Cole algum código para analisar.")
    if len(source) > MAX_SOURCE_CHARS:
        raise ValueError(f"O limite é de {MAX_SOURCE_CHARS:,} caracteres por análise.")
    selected = str(language or "").strip().casefold()
    if selected not in {"python", "javascript"}:
        raise ValueError("Linguagem não suportada. Escolha Python ou JavaScript.")

    lines = source.splitlines()
    findings = _secret_findings(source)
    todos = [
        {"line": source.count("\n", 0, match.start()) + 1, "code": match.group(0).upper()}
        for match in _TODO.finditer(source)
    ]

    if selected == "python":
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            return {
                "ok": True,
                "language": "python",
                "syntax": "invalid",
                "summary": "O Python encontrou um erro de sintaxe.",
                "metrics": {"lines": len(lines), "characters": len(source), "functions": 0, "classes": 0, "imports": 0, "branches": 0, "todos": len(todos)},
                "imports": [],
                "functions": [],
                "classes": [],
                "findings": findings + [{
                    "severity": "high",
                    "code": "SYNTAX_ERROR",
                    "message": str(exc.msg),
                    "line": int(exc.lineno or 1),
                    "column": int(exc.offset or 1),
                }],
                "todos": todos[:50],
                "executed": False,
                "stored": False,
            }
        metrics = _PythonMetrics()
        metrics.visit(tree)
        for line in metrics.dynamic_execution:
            findings.append({
                "severity": "medium",
                "code": "DYNAMIC_EXECUTION",
                "message": "Uso de eval/exec: revise a origem do conteúdo antes de executá-lo.",
                "line": line,
            })
        imports = sorted(metrics.imports)
        functions = sorted(metrics.functions, key=lambda item: (item["line"], item["name"]))[:100]
        classes = sorted(metrics.classes, key=lambda item: (item["line"], item["name"]))[:100]
        stats = {
            "lines": len(lines),
            "characters": len(source),
            "functions": len(metrics.functions),
            "classes": len(metrics.classes),
            "imports": len(imports),
            "branches": metrics.branches,
            "complexity_estimate": 1 + metrics.branches,
            "todos": len(todos),
        }
        syntax = "valid"
    else:
        imports = sorted(set(_JS_IMPORT.findall(source)))[:100]
        functions = []
        for match in _JS_FUNCTION.finditer(source):
            name = match.group(1) or match.group(2) or "(função anônima)"
            line = source.count("\n", 0, match.start()) + 1
            functions.append({"name": name, "line": line, "async": bool(re.search(r"\basync\b", match.group(0)))})
        classes = [
            {"name": match.group(1), "line": source.count("\n", 0, match.start()) + 1}
            for match in _JS_CLASS.finditer(source)
        ]
        for match in _DYNAMIC_EXECUTION.finditer(source):
            findings.append({
                "severity": "medium",
                "code": "DYNAMIC_EXECUTION",
                "message": "Uso de eval/exec: revise a origem do conteúdo antes de executá-lo.",
                "line": source.count("\n", 0, match.start()) + 1,
            })
        stats = {
            "lines": len(lines),
            "characters": len(source),
            "functions": len(functions),
            "classes": len(classes),
            "imports": len(imports),
            "branches": None,
            "complexity_estimate": None,
            "todos": len(todos),
        }
        syntax = "not_checked"
    findings.sort(key=lambda item: (item["line"], item["severity"], item["code"]))
    return {
        "ok": True,
        "language": selected,
        "syntax": syntax,
        "summary": (
            "Análise estática concluída; nenhum código foi executado."
            if syntax == "valid" else
            "Métricas estáticas concluídas. A sintaxe JavaScript não foi validada por parser completo."
        ),
        "metrics": stats,
        "imports": imports,
        "functions": functions,
        "classes": classes,
        "findings": findings[:100],
        "todos": todos[:50],
        "executed": False,
        "stored": False,
    }
