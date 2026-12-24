
import pytest
from uuid import uuid4
from unittest.mock import AsyncMock

from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

import app.agents.tools.rag_tool as rag_tool
from app.agents.state import AgentState


def build_rag_test_graph():
    """Build a minimal compiled graph containing the real ToolNode."""

    builder = StateGraph(AgentState)

    builder.add_node(
        "tools",
        ToolNode([rag_tool.retrieve_medical_knowledge]),
    )

    builder.set_entry_point("tools")
    builder.add_edge("tools", END)

    return builder.compile()


@pytest.mark.asyncio
async def test_tool_node_injects_trusted_patient_context(monkeypatch):
    user_id = uuid4()
    patient_id = uuid4()
    organization_id = uuid4()

    mock_rag_retrieve = AsyncMock(
        return_value='{"query": "cardiology", "results": [], "count": 0}'
    )

    monkeypatch.setattr(
        rag_tool,
        "rag_retrieve",
        mock_rag_retrieve,
    )

    graph = build_rag_test_graph()

    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "retrieve_medical_knowledge",
                "args": {
                    "query": "Find cardiology history",
                    "k": 4,
                },
                "id": "rag-call-1",
                "type": "tool_call",
            }
        ],
    )

    result = await graph.ainvoke(
        {
            "messages": [ai_message],
            "user_id": user_id,
            "user_role": "doctor",
            "organization_id": organization_id,
            "patient_id": patient_id,
        }
    )

    mock_rag_retrieve.assert_awaited_once_with(
        query="Find cardiology history",
        user_id=user_id,
        user_role="doctor",
        k=4,
        document_type=None,
        specialty=None,
        organization_id=organization_id,
        patient_id=patient_id,
    )

    tool_message = result["messages"][-1]

    assert tool_message.name == "retrieve_medical_knowledge"
    assert tool_message.status == "success"


@pytest.mark.asyncio
async def test_tool_node_rejects_missing_patient_context(monkeypatch):
    mock_rag_retrieve = AsyncMock()

    monkeypatch.setattr(
        rag_tool,
        "rag_retrieve",
        mock_rag_retrieve,
    )

    graph = build_rag_test_graph()

    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "retrieve_medical_knowledge",
                "args": {
                    "query": "Find cardiology history",
                    "k": 5,
                },
                "id": "rag-call-2",
                "type": "tool_call",
            }
        ],
    )

    with pytest.raises(
        ValueError,
        match="Authorized patient context is missing",
    ):
        await graph.ainvoke(
            {
                "messages": [ai_message],
                "user_id": uuid4(),
                "user_role": "doctor",
                "organization_id": uuid4(),
                "patient_id": None,
            }
        )

    # RAG retrieval must never execute without patient context.
    mock_rag_retrieve.assert_not_awaited()

    
def test_llm_cannot_supply_patient_identifiers():
    schema = (
        rag_tool.retrieve_medical_knowledge
        .tool_call_schema
        .model_json_schema()
    )

    exposed_fields = set(schema["properties"].keys())

    assert exposed_fields == {"query", "k"}
    assert "user_id" not in exposed_fields
    assert "organization_id" not in exposed_fields
    assert "patient_id" not in exposed_fields
