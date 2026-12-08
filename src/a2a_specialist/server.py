"""Standalone A2A Protocol Server (separate OS process) hosting the Policy Specialist."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import FastAPI
import uvicorn

from a2a.helpers.proto_helpers import new_data_part, new_task, new_text_part
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import (
    add_a2a_routes_to_fastapi,
    create_agent_card_routes,
    create_jsonrpc_routes,
    create_rest_routes,
)
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types.a2a_pb2 import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentProvider,
    AgentSkill,
    TaskState,
)
from a2a.utils.constants import PROTOCOL_VERSION_1_0, TransportProtocol

from src.a2a_specialist.agent import analyze_policy_with_specialist
from src.config import get_settings
from src.rag.ingestion import ensure_index_ready

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("campus_a2a_specialist")


class PolicySpecialistExecutor(AgentExecutor):
    """A2A AgentExecutor delegating policy & circular conflict analysis to CrewAI."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        raw_input = context.get_user_input()
        if context.current_task is None:
            initial_task = new_task(
                task_id=context.task_id,
                context_id=context.context_id,
                state=TaskState.TASK_STATE_SUBMITTED,
                history=[context.message] if context.message else [],
            )
            await event_queue.enqueue_event(initial_task)

        updater = TaskUpdater(
            event_queue=event_queue,
            task_id=context.task_id,
            context_id=context.context_id,
        )
        await updater.start_work()

        try:
            payload = json.loads(raw_input)
            if not isinstance(payload, dict):
                payload = {"query": str(raw_input)}
        except json.JSONDecodeError:
            payload = {"query": raw_input}

        query = str(payload.get("query") or raw_input)
        category = str(payload.get("category") or "general")
        candidate_passages = payload.get("candidate_passages") or []

        logger.info("A2A Policy Specialist received task %s: %s", context.task_id, query[:100])
        analysis = await asyncio.to_thread(
            analyze_policy_with_specialist,
            query,
            category,
            candidate_passages,
        )

        analysis_dict = analysis.model_dump()
        await updater.add_artifact(
            parts=[
                new_text_part(
                    json.dumps(analysis_dict, ensure_ascii=False),
                    media_type="application/json",
                ),
                new_data_part(analysis_dict, media_type="application/json"),
            ],
            name="policy_specialist_analysis",
        )
        summary_msg = updater.new_agent_message(
            parts=[
                new_text_part(
                    f"[{analysis.policy_status}] {analysis.specialist_summary}",
                    media_type="text/plain",
                )
            ]
        )
        await updater.complete(message=summary_msg)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        updater = TaskUpdater(
            event_queue=event_queue,
            task_id=context.task_id,
            context_id=context.context_id,
        )
        await updater.cancel()


def build_agent_card(base_url: str) -> AgentCard:
    return AgentCard(
        name="Campus Policy Specialist Agent",
        description=(
            "Separate-process A2A specialist agent for Northbridge Institute of Technology. "
            "Performs deep RAG inspection over handbooks and circulars, detects temporal "
            "amendments and inter-office conflicts, and flags missing evidence or exceptional cases."
        ),
        version="1.0.0",
        provider=AgentProvider(
            organization="Northbridge Campus Helpdesk MAS",
            url=base_url,
        ),
        capabilities=AgentCapabilities(
            streaming=False,
            push_notifications=False,
        ),
        default_input_modes=["text/plain", "application/json"],
        default_output_modes=["application/json", "text/plain"],
        supported_interfaces=[
            AgentInterface(
                protocol_binding=TransportProtocol.JSONRPC,
                url=base_url,
                protocol_version=PROTOCOL_VERSION_1_0,
            )
        ],
        skills=[
            AgentSkill(
                id="campus_policy_conflict_analysis",
                name="Campus Policy & Circular Conflict Analysis",
                description=(
                    "Analyzes attendance, examination, fee, and library policies; resolves "
                    "superseding circulars; flags unresolved inter-office conflicts and exceptions."
                ),
                tags=["rag", "campus-policy", "conflict-detection", "crewai"],
                examples=[
                    "Check whether COE/2026/03 conflicts with DA/2026/03B for internship backlog exams.",
                    "Determine medical condonation eligibility under Academic Handbook vs AC/2026/02.",
                ],
            )
        ],
    )


def create_app() -> FastAPI:
    settings = get_settings()
    ensure_index_ready()
    base_url = settings.a2a_server_url.rstrip("/")
    agent_card = build_agent_card(base_url)

    task_store = InMemoryTaskStore()
    executor = PolicySpecialistExecutor()
    handler = DefaultRequestHandler(
        agent_executor=executor,
        task_store=task_store,
        agent_card=agent_card,
    )

    app = FastAPI(title="Campus Policy Specialist A2A Server", version="1.0.0")
    add_a2a_routes_to_fastapi(
        app,
        agent_card_routes=(
            create_agent_card_routes(agent_card, card_url="/.well-known/agent-card.json")
            + create_agent_card_routes(agent_card, card_url="/.well-known/agent.json")
        ),
        jsonrpc_routes=create_jsonrpc_routes(
            handler, rpc_url="/", enable_v0_3_compat=True
        ),
        rest_routes=create_rest_routes(handler),
    )

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "service": "a2a-policy-specialist",
            "agent_name": agent_card.name,
            "a2a_url": base_url,
        }

    return app


app = create_app()


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "src.a2a_specialist.server:app",
        host=settings.a2a_server_host,
        port=settings.a2a_server_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
