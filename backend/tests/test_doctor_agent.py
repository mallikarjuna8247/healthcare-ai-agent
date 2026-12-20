
import pytest
from uuid import uuid4

from langchain_core.messages import AIMessage

from app.agents.doctor_agent import DoctorAssistantAgent
from app.agents.state import AgentConfig


class CapturingGraph:
    """Capture the initial state passed to the doctor agent graph."""

    def __init__(self):
        self.initial_state = None
        self.config = None
        self.stream_mode = None

    async def astream(self, initial_state, config, stream_mode):
        self.initial_state = initial_state
        self.config = config
        self.stream_mode = stream_mode

        yield {
            **initial_state,
            "messages": [
                *initial_state["messages"],
                AIMessage(content="Patient report reviewed."),
            ],
            "final_answer": "Patient report reviewed.",
            "metadata": {
                "iterations": 1,
                "tool_calls": 0,
            },
        }


@pytest.mark.asyncio
async def test_doctor_agent_preserves_authorized_patient_context():
    doctor_id = uuid4()
    patient_id = uuid4()
    organization_id = uuid4()

    fake_graph = CapturingGraph()

    # Avoid initializing an actual LLM or external provider.
    agent = DoctorAssistantAgent.__new__(DoctorAssistantAgent)
    agent.config = AgentConfig()
    agent.graph = fake_graph

    events = []

    async for event in agent.astream(
        message="Review this patient's cardiology report.",
        user_id=doctor_id,
        organization_id=organization_id,
        user_role="doctor",
        patient_id=patient_id,
    ):
        events.append(event)

    # Verify the trusted context passed into LangGraph.
    assert fake_graph.initial_state is not None
    assert fake_graph.initial_state["user_id"] == doctor_id
    assert fake_graph.initial_state["user_role"] == "doctor"
    assert fake_graph.initial_state["organization_id"] == organization_id

    # Critical security assertion:
    # Patient ID must not be replaced by the doctor's ID.
    assert fake_graph.initial_state["patient_id"] == patient_id
    assert fake_graph.initial_state["patient_id"] != doctor_id

    # Verify the streaming response.
    assert any(
        event.type == "text"
        and event.content == "Patient report reviewed."
        for event in events
    )

    assert events[-1].type == "done"
    assert events[-1].content == "Patient report reviewed."


@pytest.mark.asyncio
async def test_doctor_agent_rejects_missing_patient_context():
    doctor_id = uuid4()

    fake_graph = CapturingGraph()

    agent = DoctorAssistantAgent.__new__(DoctorAssistantAgent)
    agent.config = AgentConfig()
    agent.graph = fake_graph

    with pytest.raises(
        ValueError,
        match="Authorized patient context is required",
    ):
        async for _ in agent.astream(
            message="Review this patient's report.",
            user_id=doctor_id,
            patient_id=None,
        ):
            pass

    # Graph must never execute without authorized patient context.
    assert fake_graph.initial_state is None
