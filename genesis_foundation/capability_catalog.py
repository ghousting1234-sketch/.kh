"""Deterministic, queryable catalog of the 18,000 JARVIS capability compositions.

The catalog describes the product space; entries remain BACKLOG until a real
implementation is integrated, tested, and released by the host application.
No generated entry is advertised as an active device capability.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import islice, product
import re
from typing import Iterator


@dataclass(frozen=True, slots=True)
class CatalogTerm:
    term_id: str
    slug: str
    label: str


@dataclass(frozen=True, slots=True)
class CapabilityComposition:
    capability_id: str
    domain: CatalogTerm
    primitive: CatalogTerm
    pattern: CatalogTerm
    implementation_status: str = "backlog"

    def to_dict(self) -> dict[str, object]:
        return {
            "capability_id": self.capability_id,
            "domain": asdict(self.domain),
            "primitive": asdict(self.primitive),
            "pattern": asdict(self.pattern),
            "implementation_status": self.implementation_status,
        }


DOMAINS = tuple(
    CatalogTerm(f"D{i:02d}", slug, label)
    for i, (slug, label) in enumerate([
        ("conversation", "Conversation and dialogue"),
        ("reasoning", "Reasoning and problem solving"),
        ("task-planning", "Task planning"),
        ("long-term-memory", "Long-term memory"),
        ("short-term-context", "Short-term context"),
        ("personal-knowledge", "Personal knowledge base"),
        ("web-research", "Web research"),
        ("source-verification", "Source verification"),
        ("document-understanding", "Document understanding"),
        ("file-management", "File management"),
        ("code-understanding", "Code understanding"),
        ("code-generation", "Code generation"),
        ("debugging-testing", "Debugging and testing"),
        ("android-navigation", "Android navigation"),
        ("android-settings", "Android settings assistance"),
        ("app-workflows", "App-to-app workflows"),
        ("notifications", "Notifications and reminders"),
        ("calendar", "Calendar and scheduling"),
        ("voice-input", "Voice input"),
        ("speech-output", "Speech output"),
        ("wake-phrase", "Wake phrase and hands-free mode"),
        ("screen-understanding", "Screen understanding"),
        ("image-understanding", "Image understanding"),
        ("accessibility", "Accessibility assistance"),
        ("agent-orchestration", "Agent orchestration"),
        ("provider-routing", "Provider/model routing"),
        ("security-privacy", "Security and privacy"),
        ("diagnostics", "Diagnostics and observability"),
        ("personalization", "Personalization and profiles"),
        ("offline-operation", "Offline/local operation"),
    ], start=1)
)

PRIMITIVES = tuple(
    CatalogTerm(f"C{i:02d}", slug, label)
    for i, (slug, label) in enumerate([
        ("detect-intent", "Detect intent"),
        ("extract-entities", "Extract entities"),
        ("resolve-references", "Resolve references"),
        ("request-clarification", "Ask for missing information"),
        ("build-plan", "Build a plan"),
        ("decompose-task", "Decompose a task"),
        ("rank-options", "Rank options"),
        ("retrieve-context", "Retrieve context"),
        ("summarize-evidence", "Summarize evidence"),
        ("propose-action", "Generate an action proposal"),
        ("request-permission", "Request permission"),
        ("execute-approved-action", "Execute an approved action"),
        ("verify-result", "Verify the result"),
        ("recover-failure", "Recover from failure"),
        ("explain-result", "Explain the result"),
        ("save-preference", "Save a reusable preference"),
        ("create-artifact", "Create an artifact"),
        ("compare-alternatives", "Compare alternatives"),
        ("monitor-state", "Monitor a state"),
        ("handoff-agent", "Hand off to a specialized agent"),
    ], start=1)
)

PATTERNS = tuple(
    CatalogTerm(f"E{i:02d}", slug, label)
    for i, (slug, label) in enumerate([
        ("one-shot", "One-shot"),
        ("multi-step", "Multi-step"),
        ("interactive", "Interactive"),
        ("background", "Background"),
        ("scheduled", "Scheduled"),
        ("event-triggered", "Event-triggered"),
        ("user-confirmed", "User-confirmed"),
        ("read-only", "Read-only"),
        ("draft-only", "Draft-only"),
        ("reversible", "Reversible"),
        ("transactional", "Transactional"),
        ("batch", "Batch"),
        ("streaming", "Streaming"),
        ("incremental", "Incremental"),
        ("offline-first", "Offline-first"),
        ("online-first", "Online-first"),
        ("local-only", "Local-only"),
        ("hybrid-local-remote", "Hybrid local/remote"),
        ("retry-backoff", "Retry with backoff"),
        ("circuit-breaker", "Circuit-breaker guarded"),
        ("fallback-model", "Fallback model"),
        ("parallel-subtasks", "Parallel independent subtasks"),
        ("sequential-subtasks", "Sequential dependent subtasks"),
        ("approval-checkpoint", "Human approval checkpoint"),
        ("evidence-required", "Evidence-required"),
        ("time-bounded", "Time-bounded"),
        ("resource-bounded", "Resource-bounded"),
        ("privacy-restricted", "Privacy-restricted"),
        ("audited", "Audited"),
        ("self-checking", "Self-checking"),
    ], start=1)
)

TOTAL_CAPABILITIES = len(DOMAINS) * len(PRIMITIVES) * len(PATTERNS)
MAX_PAGE_SIZE = 250
_ID_PATTERN = re.compile(r"^D([0-9]{2})-C([0-9]{2})-E([0-9]{2})$")


class CapabilityCatalog:
    """Read-only catalog with stable IDs, filtering, and bounded pagination."""

    total_count = TOTAL_CAPABILITIES

    @staticmethod
    def _validate_term(value: str | None, terms: tuple[CatalogTerm, ...], name: str) -> None:
        if value is None:
            return
        if not isinstance(value, str) or value not in {term.term_id for term in terms}:
            raise ValueError(f"unknown {name}: {value!r}")

    def _filtered_terms(
        self,
        domain_id: str | None = None,
        primitive_id: str | None = None,
        pattern_id: str | None = None,
    ) -> tuple[tuple[CatalogTerm, ...], tuple[CatalogTerm, ...], tuple[CatalogTerm, ...]]:
        self._validate_term(domain_id, DOMAINS, "domain_id")
        self._validate_term(primitive_id, PRIMITIVES, "primitive_id")
        self._validate_term(pattern_id, PATTERNS, "pattern_id")
        domains = tuple(t for t in DOMAINS if domain_id is None or t.term_id == domain_id)
        primitives = tuple(t for t in PRIMITIVES if primitive_id is None or t.term_id == primitive_id)
        patterns = tuple(t for t in PATTERNS if pattern_id is None or t.term_id == pattern_id)
        return domains, primitives, patterns

    def count(
        self,
        domain_id: str | None = None,
        primitive_id: str | None = None,
        pattern_id: str | None = None,
    ) -> int:
        domains, primitives, patterns = self._filtered_terms(
            domain_id, primitive_id, pattern_id
        )
        return len(domains) * len(primitives) * len(patterns)

    def iter_all(
        self,
        domain_id: str | None = None,
        primitive_id: str | None = None,
        pattern_id: str | None = None,
    ) -> Iterator[CapabilityComposition]:
        domains, primitives, patterns = self._filtered_terms(
            domain_id, primitive_id, pattern_id
        )
        for domain, primitive, pattern in product(domains, primitives, patterns):
            yield CapabilityComposition(
                capability_id=f"{domain.term_id}-{primitive.term_id}-{pattern.term_id}",
                domain=domain,
                primitive=primitive,
                pattern=pattern,
            )

    def page(
        self,
        offset: int = 0,
        limit: int = 100,
        domain_id: str | None = None,
        primitive_id: str | None = None,
        pattern_id: str | None = None,
    ) -> dict[str, object]:
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_PAGE_SIZE:
            raise ValueError(f"limit must be between 1 and {MAX_PAGE_SIZE}")
        total = self.count(domain_id, primitive_id, pattern_id)
        entries = list(islice(
            self.iter_all(domain_id, primitive_id, pattern_id),
            offset,
            offset + limit,
        ))
        return {
            "total": total,
            "offset": offset,
            "limit": limit,
            "returned": len(entries),
            "has_more": offset + len(entries) < total,
            "entries": [entry.to_dict() for entry in entries],
        }

    def get(self, capability_id: str) -> CapabilityComposition:
        if not isinstance(capability_id, str):
            raise ValueError("capability_id must be a string")
        match = _ID_PATTERN.fullmatch(capability_id)
        if match is None:
            raise ValueError("capability_id must use DNN-CNN-ENN format")
        domain_id, primitive_id, pattern_id = (
            f"D{int(match.group(1)):02d}",
            f"C{int(match.group(2)):02d}",
            f"E{int(match.group(3)):02d}",
        )
        if not all(
            identifier in {term.term_id for term in terms}
            for identifier, terms in (
                (domain_id, DOMAINS),
                (primitive_id, PRIMITIVES),
                (pattern_id, PATTERNS),
            )
        ):
            raise ValueError(f"unknown capability_id: {capability_id}")
        return next(self.iter_all(domain_id, primitive_id, pattern_id))

    def manifest(self) -> dict[str, object]:
        return {
            "catalog_version": "1.0.0",
            "total_capabilities": self.total_count,
            "domain_count": len(DOMAINS),
            "primitive_count": len(PRIMITIVES),
            "execution_pattern_count": len(PATTERNS),
            "status_semantics": {
                "backlog": "Catalogued composition; not implemented or enabled.",
            },
            "domains": [asdict(term) for term in DOMAINS],
            "primitives": [asdict(term) for term in PRIMITIVES],
            "patterns": [asdict(term) for term in PATTERNS],
        }
