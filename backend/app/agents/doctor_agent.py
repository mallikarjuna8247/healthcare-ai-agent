"""Doctor Assistant Agent using LangGraph and GroqCloud."""

import json
from typing import Any
from uuid import UUID

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from app.db.session import AsyncSessionLocal
from app.security.patient_access import verify_doctor_patient_assignment

from app.agents.state import AgentState, AgentConfig, AgentMessage
from app.agents.tools.rag_tool import retrieve_medical_knowledge
from app.services.llm_provider import create_chat_model


DOCTOR_SYSTEM_PROMPT = """You are a clinical decision-support AI assistant
designed for qualified healthcare professionals.

Your responsibilities:
1. Support clinicians with evidence-based clinical knowledge.
2. Explain medical concepts, guidelines, and clinical terminology.
3. Help clinicians review differential diagnosis considerations.
4. Provide information about pharmacology, contraindications, and
   potential drug interactions when supported by reliable evidence.
5. Retrieve relevant clinical knowledge using the available RAG tool.
6. Provide references and citations for retrieved information.

IMPORTANT CLINICAL SAFETY GUIDELINES:
- You are a clinical decision-support tool, not a replacement for
  professional medical judgment.
- Do not claim certainty when evidence is limited or unavailable.
- Clearly distinguish established evidence from clinical considerations.
- Never fabricate research papers, guidelines, citations, or references.
- Use the clinical knowledge retrieval tool when relevant.
- Explain when retrieved information is insufficient to answer a question.
- Consider patient-specific factors only when they are explicitly
  provided and authorized for use.
- Do not assume access to patient medical records.
- Do not independently prescribe medication or make final clinical decisions.
- Encourage verification against current clinical guidelines and
  institutional protocols.

Respond professionally and use appropriate medical terminology.
"""


class DoctorAssistantAgent:
    """Clinical decision-support assistant for authenticated doctors."""

    def __init__(self, config: AgentConfig | None = None):
        self.config = config or AgentConfig()

        self.llm = self._create_llm()
        self.tools = [retrieve_medical_knowledge]
        self.tool_node = ToolNode(self.tools)

        self.graph = self._build_graph()

    def _create_llm(self):
        """Create the Doctor AI model using the configured doctor provider."""

        return create_chat_model(
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            streaming=self.config.enable_streaming,
            role="doctor",
        )

    def _build_graph(self) -> StateGraph:
        """Build the Doctor Agent LangGraph workflow."""

        workflow = StateGraph(AgentState)

        workflow.add_node("agent", self._call_agent)
        workflow.add_node("tools", self.tool_node)
        workflow.add_node("format_response", self._format_response)

        workflow.set_entry_point("agent")

        workflow.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "tools": "tools",
                "format": "format_response",
            },
        )

        workflow.add_edge("tools", "agent")
        workflow.add_edge("format_response", END)

        return workflow.compile()

    def _should_continue(self, state: AgentState) -> str:
        """Determine whether the LLM should execute tools or finish."""

        iteration_count = state.get("iteration_count", 0)
        max_iterations = state.get(
            "max_iterations",
            self.config.max_iterations,
        )

        if iteration_count >= max_iterations:
            return "format"

        last_message = state["messages"][-1]

        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "tools"

        return "format"

    async def _call_agent(
        self,
        state: AgentState,
        config: RunnableConfig,
    ) -> dict[str, Any]:
        """Invoke the Doctor LLM with the current conversation."""

        messages = list(state["messages"])

        if not any(isinstance(m, SystemMessage) for m in messages):
            messages.insert(
                0,
                SystemMessage(content=DOCTOR_SYSTEM_PROMPT),
            )

        llm_with_tools = self.llm.bind_tools(self.tools)

        iteration_count = state.get("iteration_count", 0) + 1

        response = await llm_with_tools.ainvoke(messages, config)

        return {
            "messages": [response],
            "iteration_count": iteration_count,
        }

    async def _format_response(
        self,
        state: AgentState,
    ) -> dict[str, Any]:
        """Extract the final answer and citations from tool results."""

        last_message = state["messages"][-1]

        citations = []
        tool_call_count = 0

        for message in state["messages"]:
            if not isinstance(message, ToolMessage):
                continue

            tool_call_count += 1

            try:
                result_data = message.content

                if isinstance(result_data, str):
                    result_data = json.loads(result_data)

                for doc in result_data.get("results", []):
                    citations.append({
                        "source": doc.get("filename", "Unknown"),
                        "document_id": doc.get("document_id"),
                        "chunk_id": doc.get("chunk_id"),
                        "similarity_score": doc.get("similarity_score"),
                        "specialty": doc.get("specialty"),
                    })

            except (json.JSONDecodeError, TypeError, AttributeError):
                continue

        # Deduplicate citations.
        seen = set()
        unique_citations = []

        for citation in citations:
            key = (
                citation.get("document_id"),
                citation.get("chunk_id"),
            )

            if key not in seen:
                seen.add(key)
                unique_citations.append(citation)

        return {
            "final_answer": (
                last_message.content
                if hasattr(last_message, "content")
                else str(last_message)
            ),
            "citations": unique_citations[:5],
            "metadata": {
                "iterations": state.get("iteration_count", 0),
                "tool_calls": tool_call_count,
                "agent_type": "doctor_assistant",
            },
        }

    async def arun(
        self,
        message: str,
        user_id: UUID | None = None,
        conversation_id: UUID | None = None,
        organization_id: UUID | None = None,
        user_role: str = "doctor",
        patient_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Execute a non-streaming Doctor Agent request."""

        if user_id is None:
            raise ValueError("Authenticated doctor context is required.")

        if user_role != "doctor":
            raise ValueError("Doctor role is required.")

        if organization_id is None:
            raise ValueError("Organization context is required.")

        if patient_id is None:
            raise ValueError("Authorized patient context is required.")

        async with AsyncSessionLocal() as db:
            patient_id = await verify_doctor_patient_assignment(
                db=db,
                doctor_id=user_id,
                patient_id=patient_id,
                organization_id=organization_id,
            )

        initial_state = AgentState(
            messages=[HumanMessage(content=message)],
            user_id=user_id,
            user_role=user_role,
            organization_id=organization_id,
            conversation_id=conversation_id,
            agent_type="doctor_assistant",
            current_agent="doctor_assistant",
            iteration_count=0,
            max_iterations=self.config.max_iterations,
            tool_results=[],
            retrieved_documents=[],
            final_answer=None,
            citations=[],
            metadata={},
            error=None,
            should_retry=False,
            patient_id=patient_id,
        )

        config = {
            "recursion_limit": self.config.recursion_limit,
        }

        result = await self.graph.ainvoke(
            initial_state,
            config=config,
        )

        return {
            "answer": result.get("final_answer", ""),
            "citations": result.get("citations", []),
            "metadata": result.get("metadata", {}),
        }

    async def astream(
        self,
        message: str,
        user_id: UUID | None = None,
        conversation_id: UUID | None = None,
        organization_id: UUID | None = None,
        user_role: str = "doctor",
        patient_id: UUID | None = None,
    ):
        """Stream Doctor Agent responses."""

        if user_id is None:
            raise ValueError("Authenticated doctor context is required.")

        if user_role != "doctor":
            raise ValueError("Doctor role is required.")

        if organization_id is None:
            raise ValueError("Organization context is required.")

        if patient_id is None:
            raise ValueError("Authorized patient context is required.")

        # Independently verify doctor-patient assignment.
        async with AsyncSessionLocal() as db:
            patient_id = await verify_doctor_patient_assignment(
                db=db,
                doctor_id=user_id,
                patient_id=patient_id,
                organization_id=organization_id,
            )

        initial_state = AgentState(
            messages=[HumanMessage(content=message)],
            user_id=user_id,
            user_role=user_role,
            organization_id=organization_id,
            conversation_id=conversation_id,
            agent_type="doctor_assistant",
            current_agent="doctor_assistant",
            iteration_count=0,
            max_iterations=self.config.max_iterations,
            tool_results=[],
            retrieved_documents=[],
            final_answer=None,
            citations=[],
            metadata={},
            error=None,
            should_retry=False,
            patient_id=patient_id,
        )

        config = {
            "recursion_limit": self.config.recursion_limit,
        }

        final_state = None
        processed_message_ids = set()

        async for chunk in self.graph.astream(
            initial_state,
            config=config,
            stream_mode="values",
        ):
            final_state = chunk

            last_msg = chunk["messages"][-1]
            message_id = getattr(last_msg, "id", None)

            if message_id and message_id in processed_message_ids:
                continue

            if message_id:
                processed_message_ids.add(message_id)

            if isinstance(last_msg, AIMessage):
                if last_msg.tool_calls:
                    for tool_call in last_msg.tool_calls:
                        yield AgentMessage(
                            type="tool_call",
                            tool_name=tool_call["name"],
                            tool_args=tool_call["args"],
                        )

                elif last_msg.content:
                    yield AgentMessage(
                        type="text",
                        content=last_msg.content,
                    )

        if final_state is None:
            raise RuntimeError(
                "Doctor Agent graph completed without producing a state."
            )

        yield AgentMessage(
            type="done",
            content=final_state.get("final_answer", ""),
            metadata={
                "citations": final_state.get("citations", []),
                "iterations": final_state.get("metadata", {}).get(
                    "iterations", 0
                ),
                "tool_calls": final_state.get("metadata", {}).get(
                    "tool_calls", 0
                ),
                "agent_type": "doctor_assistant",
            },
        )


def create_doctor_agent(
    config: AgentConfig | None = None,
) -> DoctorAssistantAgent:
    """Factory function for creating the Doctor Agent."""

    return DoctorAssistantAgent(config)
