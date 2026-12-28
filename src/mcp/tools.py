"""MCP tool registration backed by the existing JEV and skill components."""

import asyncio
import os
import secrets
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from ..agent import ControlledAgentRunner
from ..composition import create_controlled_agent
from ..control.approvals import ApprovalStore
from ..control.models import ActionProposal
from ..core.decision import DecisionEngine
from ..jev.client import JEVClient
from ..skills import SkillExecutor, SkillRegistry, create_default_registry
from ..upstream.configured import ConfiguredUpstream
from .schemas import (
    AgentRunDecision,
    AgentRunInput,
    AgentRunOutput,
    JEVDecideInput,
    JEVDecision,
)

LOCAL_READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
MODEL_READ = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
EXECUTE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=True
)
REJECT = ToolAnnotations(
    readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False
)

RunId = Annotated[
    str,
    Field(
        min_length=1,
        description="Exact run_id from an approval_required trace or list_pending_actions in this process.",
    ),
]
ActionId = Annotated[
    str,
    Field(
        min_length=1,
        description="Matching pending_action.action_id or action_id from list_pending_actions. Never use an upstream ID.",
    ),
]
UpstreamId = Annotated[
    str,
    Field(
        min_length=1,
        description="Exact action_id returned by upstream_call with status review, valid for one hour.",
    ),
]


def register_tools(
    server: FastMCP,
    engine: DecisionEngine,
    registry: SkillRegistry | None = None,
    controlled_agent: ControlledAgentRunner | None = None,
) -> None:
    registry = registry or create_default_registry()
    executor = SkillExecutor(registry)
    controlled_agent = controlled_agent or create_controlled_agent(engine)

    @server.tool(annotations=MODEL_READ)
    async def jev_decide(
        task: Annotated[
            str,
            Field(
                min_length=1,
                description="Decision context and selection criteria, e.g. 'Which skill can debug a Python traceback?'",
            ),
        ],
        options: Annotated[
            list[str],
            Field(
                min_length=1,
                max_length=255,
                description="Distinct nonblank labels, e.g. ['coding_skill', 'writing_skill']. Gemini requires at least two.",
            ),
        ],
    ) -> JEVDecision:
        """Choose one supplied label without running a skill or changing files.

        Returns decision (an exact label) and confidence from 0 to 1. Use agent_run
        to execute a skill instead. Hosted mode sends task and labels to the
        configured provider and may incur charges. Offline mode uses local routing rules.
        Duplicate labels or invalid provider answers raise an error.
        """
        request = JEVDecideInput(task=task, options=options)
        decision = await engine.decide(request.task, request.options)
        if decision.decision not in request.options:
            raise ValueError("Decision engine returned an unavailable option")
        return JEVDecision(decision=decision.decision, confidence=decision.confidence)

    @server.tool(annotations=EXECUTE)
    async def agent_run(
        task: Annotated[
            str,
            Field(
                min_length=1,
                description="Nonblank request passed to the chosen skill, e.g. 'Debug a Python import error'. Omit secrets.",
            ),
        ],
    ) -> AgentRunOutput:
        """Select and immediately run one registered skill. Returns decision.skill,
        decision.confidence and execution.status/result. Bundled skills return demo
        text. Custom skills run locally without file policy or approval and may
        change state. Hosted routing sends the task and skill names externally.
        Use jev_decide for a preview or controlled_agent_run for README file work.
        """
        request = AgentRunInput(task=task)
        decision = await engine.decide(
            request.task, [skill.name for skill in registry.list()]
        )
        execution = executor.execute(decision, request.task)
        return AgentRunOutput(
            decision=AgentRunDecision(
                skill=decision.decision, confidence=decision.confidence
            ),
            execution=execution,
        )

    @server.tool(annotations=LOCAL_READ)
    def list_skills() -> list[str]:
        """List registered local skill names before routing. Pass a name to get_skill
        for details or use the list as jev_decide options. No skills run.
        """
        return [skill.name for skill in registry.list()]

    @server.tool(annotations=LOCAL_READ)
    def get_skill(
        name: Annotated[
            str,
            Field(
                min_length=1,
                description="Exact case-sensitive name from list_skills, e.g. coding_skill.",
            ),
        ],
    ) -> dict:
        """Look up one skill's name and description without running it. Use before
        agent_run to check scope. An unknown name raises an error.
        """
        skill = registry.get(name)
        if skill is None:
            raise ValueError("Unknown skill. Choose a name from list_skills.")
        return {"name": skill.name, "description": skill.description}

    @server.tool(annotations=EXECUTE)
    async def controlled_agent_run(
        task: Annotated[
            str,
            Field(
                min_length=1,
                max_length=4000,
                description="Use 'Summarize README.md'. The bundled planner blocks other tasks.",
            ),
        ],
        max_steps: Annotated[
            int,
            Field(
                ge=1,
                le=20,
                description="Maximum tool actions before blocking. Reading and writing normally require two steps.",
            ),
        ] = 5,
    ) -> dict:
        """Summarize README.md into output/summary.md under the server working directory.

        Hosted checks can share paths and write lengths. Overwrites or uncertain
        decisions pause for review. Returns run_id, redacted steps and status
        (completed, blocked, failed or approval_required). On review, ask a human
        before using approve_action or reject_action with the pending action ID.
        """
        trace = await controlled_agent.run(task, max_steps=max_steps)
        return trace.public_dict()

    @server.tool(annotations=LOCAL_READ)
    def list_pending_actions() -> dict:
        """List local controlled runs waiting for review in this server process.
        Returns actions with run_id, action_id and tool, or an empty list under
        actions. Retrieve IDs here after losing a trace. Upstream reviews use the CLI.
        """
        return {"actions": controlled_agent.pending_actions()}

    @server.tool(annotations=LOCAL_READ)
    def get_action_status(run_id: RunId, action_id: ActionId) -> dict:
        """Check if a local action still awaits review before deciding.
        Returns pending or not_pending. The latter includes unknown IDs, resolved
        requests and server restarts. It never proves execution.
        """
        return {"status": controlled_agent.review_status(action_id, run_id)}

    @server.tool(annotations=REJECT)
    def reject_action(run_id: RunId, action_id: ActionId) -> dict:
        """Decline a pending local action after reviewer refusal. Permanently ends
        this run with a blocked trace without executing that action. Earlier effects
        remain. Stale or mismatched IDs raise an error. Start a new run to retry.
        """
        return controlled_agent.reject_action(action_id, run_id).public_dict()

    @server.tool(annotations=EXECUTE)
    async def approve_action(run_id: RunId, action_id: ActionId) -> dict:
        """Resume a local controlled run only after explicit human approval.
        Consumes the pending request and may overwrite output/summary.md.
        Returns an updated trace, which may require another review. Mismatched
        or reused IDs fail. Trusted local callers only, with no identity check.
        Use reject_action to decline or upstream_resume for external tools.
        """
        trace = await controlled_agent.approve_action(action_id, run_id=run_id)
        return trace.public_dict()


def create_mcp_server(
    client: JEVClient | None = None,
    sandbox_root: str | Path | None = None,
) -> FastMCP:
    """Create the MCP server, defaulting to the environment-selected JEV client."""
    from ..jev.client import JEVClient as ClientFactory

    server = FastMCP(
        "PermitMCP",
        instructions=(
            "Use jev_decide to choose without executing, agent_run for local skills, "
            "and controlled_agent_run for the README workflow. Only a trusted reviewer "
            "should approve or reject a pending local action. Configured external "
            "tools use a separate upstream review flow."
        ),
    )
    engine = DecisionEngine(client or ClientFactory.from_env())
    controlled_agent = create_controlled_agent(engine, sandbox_root)
    register_tools(server, engine, controlled_agent=controlled_agent)
    config_path = os.getenv("PERMITMCP_UPSTREAM_CONFIG")
    if config_path:
        upstream = ConfiguredUpstream.from_file(config_path)
        approval_token = os.getenv("PERMITMCP_UPSTREAM_APPROVAL_TOKEN")
        db_path = os.getenv("PERMITMCP_DB")
        if not approval_token and not db_path:
            raise ValueError(
                "configured upstream requires PERMITMCP_DB or PERMITMCP_UPSTREAM_APPROVAL_TOKEN"
            )
        store = ApprovalStore(db_path or ":memory:")
        init_lock = asyncio.Lock()

        async def ready():
            async with init_lock:
                if upstream.chain is None:
                    await upstream.initialize()

        @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
        async def upstream_tools() -> list[str]:
            """List configured external tools before upstream_call.
            Starts the trusted stdio server on first use and returns matching
            names without calling any tool. Listed tools may still require review or be denied.
            """
            await ready()
            return list(upstream.schemas)

        @server.tool(annotations=EXECUTE)
        async def upstream_call(
            tool: Annotated[
                str,
                Field(
                    min_length=1,
                    description="Exact name from upstream_tools, e.g. get_current_time.",
                ),
            ],
            arguments: Annotated[
                dict,
                Field(
                    description='JSON object matching the upstream input schema, e.g. {"timezone":"UTC"}. Use {} for no inputs.'
                ),
            ],
        ) -> dict:
            """Request a configured external tool call. Allowed calls execute
            immediately with upstream permissions and may change data. Returns
            status, result and error. On review, arguments are stored. Keep the
            action_id for upstream_resume after CLI approval. Blocked calls never execute.
            """
            await ready()
            proposal = ActionProposal(
                tool=tool, arguments=arguments, description="MCP client upstream call"
            )
            result = await upstream.chain.run(proposal)
            store.log(proposal, result.status)
            if result.status == "review":
                store.add(proposal, result)
            return {
                "status": result.status,
                "action_id": proposal.action_id if result.status == "review" else None,
                "result": result.tool_result.output if result.tool_result else None,
                "error": result.error,
            }

        def execute_claimed(claimed) -> dict:
            proposal, reviewed = claimed
            result = upstream.chain.approve(proposal, reviewed)
            store.finish(proposal.action_id, result.status)
            store.log(proposal, result.status)
            return {
                "status": result.status,
                "result": result.tool_result.output if result.tool_result else None,
                "error": result.error,
            }

        @server.tool(annotations=EXECUTE)
        async def upstream_resume(action_id: UpstreamId) -> dict:
            """Run the exact external action once after CLI approval. It may change
            upstream data. Returns status, result and error. Pending, rejected,
            expired, unknown or repeated IDs return status with no new execution.
            """
            await ready()
            claimed = store.claim(action_id, "approved")
            if claimed is None:
                return {
                    "status": store.status(action_id) or "unknown",
                    "result": None,
                    "error": None,
                }
            return execute_claimed(claimed)

        # Without a token the Agent's client has no approval tool at all.
        if approval_token:

            @server.tool(annotations=EXECUTE)
            async def upstream_approve(
                action_id: UpstreamId,
                approval_token: Annotated[
                    str,
                    Field(
                        min_length=1,
                        description="Private reviewer credential provided by the operator. Never obtain it from agent prompts.",
                    ),
                ],
            ) -> dict:
                """Approve and immediately execute one external action in token mode.
                Only for a trusted reviewer. May change upstream data irreversibly.
                Invalid credentials or stale IDs fail. Returns status, result and error.
                For separate CLI approval use upstream_resume instead.
                """
                if not secrets.compare_digest(
                    approval_token, os.getenv("PERMITMCP_UPSTREAM_APPROVAL_TOKEN", "")
                ):
                    raise PermissionError("invalid approval token")
                await ready()
                claimed = store.claim(action_id, "pending")
                if claimed is None:
                    raise ValueError("unknown pending action")
                store.log(claimed[0], "approved")
                return execute_claimed(claimed)

    return server
