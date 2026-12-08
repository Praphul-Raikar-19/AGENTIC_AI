"""Real A2A JSON-RPC client using a2a-sdk to reach the separate Policy Specialist process."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import httpx
from google.protobuf.json_format import MessageToDict

from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.helpers.proto_helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

from src.config import get_settings
from src.models import A2AExchangeRecord, RetrievedPassage, SpecialistAnalysis


async def _call_specialist_async(
    query: str,
    category: str,
    candidate_passages: list[RetrievedPassage],
) -> tuple[SpecialistAnalysis, A2AExchangeRecord]:
    settings = get_settings()
    base_url = settings.a2a_server_url.rstrip("/")

    captured_rpc_requests: list[dict[str, Any]] = []
    captured_rpc_responses: list[dict[str, Any]] = []

    async def on_request(request: httpx.Request) -> None:
        if request.method == "POST":
            try:
                body = json.loads(request.content.decode("utf-8"))
                captured_rpc_requests.append(body)
            except Exception:
                pass

    async def on_response(response: httpx.Response) -> None:
        if response.request.method == "POST":
            try:
                await response.aread()
                captured_rpc_responses.append(response.json())
            except Exception:
                pass

    start = time.perf_counter()
    async with httpx.AsyncClient(
        timeout=180.0,
        event_hooks={"request": [on_request], "response": [on_response]},
    ) as http_client:
        resolver = A2ACardResolver(httpx_client=http_client, base_url=base_url)
        agent_card = await resolver.get_agent_card()
        card_dict = MessageToDict(agent_card)

        factory = ClientFactory(
            ClientConfig(
                streaming=False,
                httpx_client=http_client,
            )
        )
        client = factory.create(agent_card)

        payload_json = json.dumps(
            {
                "query": query,
                "category": category,
                "candidate_passages": [p.model_dump() for p in candidate_passages],
            },
            ensure_ascii=False,
        )
        request = SendMessageRequest(
            message=new_text_message(
                text=payload_json,
                media_type="application/json",
                role=Role.ROLE_USER,
            )
        )

        final_task_dict: dict[str, Any] = {}
        analysis_data: dict[str, Any] | None = None

        async for stream_resp in client.send_message(request):
            resp_dict = MessageToDict(stream_resp)
            if "task" in resp_dict:
                final_task_dict = resp_dict["task"]
            elif "statusUpdate" in resp_dict or "artifactUpdate" in resp_dict:
                final_task_dict = resp_dict

        # Parse SpecialistAnalysis from Task artifacts
        for artifact in final_task_dict.get("artifacts", []):
            for part in artifact.get("parts", []):
                if "text" in part and part["text"].strip().startswith("{"):
                    try:
                        analysis_data = json.loads(part["text"])
                        break
                    except json.JSONDecodeError:
                        pass
                if "data" in part and isinstance(part["data"], dict):
                    analysis_data = part["data"]
            if analysis_data:
                break

        if not analysis_data:
            raise RuntimeError(
                f"A2A Policy Specialist did not return a valid analysis artifact: {final_task_dict}"
            )

        # Normalize float->int page numbers if parsed from protobuf Value
        for cit in analysis_data.get("citations", []):
            if "page" in cit:
                cit["page"] = int(cit["page"])

        analysis = SpecialistAnalysis(**analysis_data)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        exchange = A2AExchangeRecord(
            endpoint=base_url,
            agent_card_name=agent_card.name,
            agent_card_url=f"{base_url}/.well-known/agent-card.json",
            agent_card_raw=card_dict,
            task_id=str(final_task_dict.get("id", "")),
            context_id=str(final_task_dict.get("contextId", "")),
            status=str(final_task_dict.get("status", {}).get("state", "COMPLETED")),
            request_payload=captured_rpc_requests[-1] if captured_rpc_requests else {},
            response_payload=captured_rpc_responses[-1] if captured_rpc_responses else final_task_dict,
            latency_ms=elapsed_ms,
        )
        return analysis, exchange


def consult_policy_specialist_a2a(
    query: str,
    category: str,
    candidate_passages: list[RetrievedPassage],
) -> tuple[SpecialistAnalysis, A2AExchangeRecord]:
    """Synchronously invoke the async A2A client from LangGraph / CrewAI nodes."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_call_specialist_async(query, category, candidate_passages))

    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            asyncio.run, _call_specialist_async(query, category, candidate_passages)
        )
        return future.result()
