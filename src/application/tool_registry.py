"""Restricted tool registry with per-agent allow-lists and approval gating."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from uuid import UUID

from src.domain.errors import ApprovalRequiredError, ToolNotAllowedError
from src.domain.models import AgentRole, ApprovalRequest, ToolName

ApprovalLookup = Callable[[UUID], ApprovalRequest | None]


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Metadata describing a registered tool and its safety policy."""

    name: ToolName
    description: str
    side_effecting: bool = False
    requires_approval: bool = False


DEFAULT_TOOL_DEFINITIONS: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        name=ToolName.SEARCH_CORPUS,
        description="Search the indexed curriculum and standards corpus via hybrid RAG.",
        side_effecting=False,
        requires_approval=False,
    ),
    ToolDefinition(
        name=ToolName.CHECK_BLOOM_RUBRIC,
        description="Check learning objectives or items against Bloom's taxonomy rubric.",
        side_effecting=False,
        requires_approval=False,
    ),
    ToolDefinition(
        name=ToolName.VALIDATE_ASSESSMENT_ITEMS,
        description="Run automated structural, citation, and distractor quality checks.",
        side_effecting=False,
        requires_approval=False,
    ),
    ToolDefinition(
        name=ToolName.EXPORT_CURRICULUM_PACKAGE,
        description="Export an approved curriculum and assessment package to DOCX/PDF.",
        side_effecting=True,
        requires_approval=True,
    ),
)

DEFAULT_AGENT_TOOL_ALLOWLIST: dict[AgentRole, frozenset[ToolName]] = {
    AgentRole.ORCHESTRATOR: frozenset(),
    AgentRole.STANDARDS_MAPPER: frozenset(
        {ToolName.SEARCH_CORPUS, ToolName.CHECK_BLOOM_RUBRIC}
    ),
    AgentRole.CURRICULUM_DESIGNER: frozenset(
        {ToolName.SEARCH_CORPUS, ToolName.CHECK_BLOOM_RUBRIC}
    ),
    AgentRole.ITEM_GENERATOR: frozenset(
        {ToolName.SEARCH_CORPUS, ToolName.CHECK_BLOOM_RUBRIC}
    ),
    AgentRole.VALIDATOR: frozenset(
        {ToolName.CHECK_BLOOM_RUBRIC, ToolName.VALIDATE_ASSESSMENT_ITEMS}
    ),
    AgentRole.EXPORTER: frozenset({ToolName.EXPORT_CURRICULUM_PACKAGE}),
}


class ToolRegistry:
    """Enforces per-agent tool allow-lists and human approval gates."""

    def __init__(
        self,
        tools: tuple[ToolDefinition, ...] = DEFAULT_TOOL_DEFINITIONS,
        allowlist: Mapping[AgentRole, frozenset[ToolName]] | None = None,
        approval_lookup: ApprovalLookup | None = None,
    ) -> None:
        self._tools: dict[ToolName, ToolDefinition] = {tool.name: tool for tool in tools}
        self._allowlist: dict[AgentRole, frozenset[ToolName]] = dict(
            allowlist if allowlist is not None else DEFAULT_AGENT_TOOL_ALLOWLIST
        )
        self._approval_lookup = approval_lookup

    def get_tool(self, tool_name: ToolName) -> ToolDefinition:
        """Return the definition for a registered tool or raise ToolNotAllowedError."""
        tool = self._tools.get(tool_name)
        if tool is None:
            raise ToolNotAllowedError(f"Tool '{tool_name}' is not registered.")
        return tool

    def allowed_tools_for(self, agent_role: AgentRole) -> frozenset[ToolName]:
        """Return the immutable set of tool names permitted for an agent role."""
        return self._allowlist.get(agent_role, frozenset())

    def authorize(
        self,
        agent_role: AgentRole,
        tool_name: ToolName,
        *,
        run_id: UUID | None = None,
        approval_request_id: UUID | None = None,
        approval_request: ApprovalRequest | None = None,
    ) -> ToolDefinition:
        """Verify that an agent role may invoke a tool under current approval policy.

        Side-effecting tools (such as ``export_curriculum_package``) are strictly
        blocked unless an approved ``ApprovalRequest`` (status ``approved`` or
        ``edited_and_approved``) is provided or resolved via ``approval_lookup``.
        """
        tool = self.get_tool(tool_name)

        allowed = self.allowed_tools_for(agent_role)
        if tool_name not in allowed:
            raise ToolNotAllowedError(
                f"Agent role '{agent_role}' is not allowed to invoke tool '{tool_name}'."
            )

        if tool.side_effecting or tool.requires_approval:
            self._verify_approval(
                tool=tool,
                run_id=run_id,
                approval_request_id=approval_request_id,
                approval_request=approval_request,
            )

        return tool

    def _verify_approval(
        self,
        *,
        tool: ToolDefinition,
        run_id: UUID | None,
        approval_request_id: UUID | None,
        approval_request: ApprovalRequest | None,
    ) -> ApprovalRequest:
        resolved = approval_request

        if resolved is None:
            if approval_request_id is None:
                raise ApprovalRequiredError(
                    f"Tool '{tool.name}' is side-effecting and requires an approved "
                    "ApprovalRequest ID."
                )
            if self._approval_lookup is None:
                raise ApprovalRequiredError(
                    f"Tool '{tool.name}' requires approval verification, "
                    "but no approval_lookup is configured."
                )
            resolved = self._approval_lookup(approval_request_id)
            if resolved is None:
                raise ApprovalRequiredError(
                    f"ApprovalRequest '{approval_request_id}' was not found."
                )

        if approval_request_id is not None and resolved.id != approval_request_id:
            raise ApprovalRequiredError(
                f"ApprovalRequest ID mismatch: expected '{approval_request_id}', "
                f"got '{resolved.id}'."
            )

        if run_id is not None and resolved.agent_run_id != run_id:
            raise ApprovalRequiredError(
                f"ApprovalRequest '{resolved.id}' does not belong to run '{run_id}'."
            )

        if not resolved.is_approved:
            raise ApprovalRequiredError(
                f"ApprovalRequest '{resolved.id}' has status '{resolved.status}' and "
                f"cannot authorize side-effecting tool '{tool.name}'."
            )

        return resolved
