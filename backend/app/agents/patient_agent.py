"""Patient Assistant Agent using LangGraph."""

from typing import Any
from uuid import UUID

from langchain_aws import ChatBedrock
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from app.agents.state import AgentState, AgentConfig, AgentMessage
from app.agents.tools.rag_tool import retrieve_medical_knowledge
from app.core.config import settings


# System prompt for patient assistant
PATIENT_SYSTEM_PROMPT = """You are a helpful, empathetic healthcare AI assistant for patients. Your role is to:

1. Provide accurate, evidence-based health information
2. Help patients understand medical concepts and terminology
3. Support patients in preparing for healthcare appointments
4. Guide patients on when to seek professional medical care
5. Assist with medication adherence and lifestyle questions

IMPORTANT GUIDELINES:
- NEVER provide medical diagnoses or treatment recommendations
- ALWAYS encourage consultation with qualified healthcare professionals
- Use the RAG tool to retrieve current, evidence-based information
- Cite sources when providing medical information
- Be empathetic, clear, and avoid medical jargon when possible
- If unsure or if the question involves urgent/emergency symptoms, direct to seek immediate care

Your responses should be helpful, safe, and empower patients to make informed decisions about their health."""


class PatientAssistantAgent:
    """Patient-facing healthcare assistant agent."""

    def __init__(self, config: AgentConfig | None = None):
        self.config = config or AgentConfig()
        self.llm = self._create_llm()
        self.tools = [retrieve_medical_knowledge]
        self.tool_node = ToolNode(self.tools)
        self.graph = self._build_graph()

    def _create_llm(self) -> ChatBedrock:
        """Create Bedrock LLM instance."""
        return ChatBedrock(
            model_id=settings.LLM_MODEL_ID or "anthropic.claude-3-5-sonnet-20241022-v2:0",
            model_kwargs={
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            },
            region_name=settings.AWS_REGION,
            streaming=self.config.enable_streaming,
        )

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(AgentState)

        # Nodes
        workflow.add_node("agent", self._call_agent)
        workflow.add_node("tools", self.tool_node)
        workflow.add_node("format_response", self._format_response)

        # Edges
        workflow.set_entry_point("agent")

        # Agent decides whether to use tools
        workflow.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "tools": "tools",
                "format": "format_response",
            },
        )

        # After tools, go back to agent
        workflow.add_edge("tools", "agent")

        # Format response and end
        workflow.add_edge("format_response", END)

        return workflow.compile()

    def _should_continue(self, state: AgentState) -> str:
        """Determine if agent should use tools or finish."""
        last_message = state["messages"][-1]

        # Check if the last message has tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"

        # Check iteration limit
        if state.iteration_count >= state.max_iterations:
            return "format"

        return "format"

    async def _call_agent(self, state: AgentState, config: RunnableConfig) -> dict[str, Any]:
        """Call the LLM with current state."""
        # Prepare messages with system prompt
        messages = list(state["messages"])

        # Add system prompt if not present
        if not any(isinstance(m, SystemMessage) for m in messages):
            messages.insert(0, SystemMessage(content=PATIENT_SYSTEM_PROMPT))

        # Bind tools to LLM
        llm_with_tools = self.llm.bind_tools(self.tools)

        # Increment iteration count
        state.iteration_count += 1

        # Call LLM
        response = await llm_with_tools.ainvoke(messages, config)

        return {"messages": [response]}

    async def _format_response(self, state: AgentState) -> dict[str, Any]:
        """Format final response with citations."""
        last_message = state["messages"][-1]

        # Extract citations from tool results
        citations = []
        for tool_result in state.tool_results:
            try:
                result_data = tool_result.get("result", "{}")
                if isinstance(result_data, str):
                    import json
                    result_data = json.loads(result_data)
                for doc in result_data.get("results", []):
                    citations.append({
                        "source": doc.get("filename", "Unknown"),
                        "document_id": doc.get("document_id"),
                        "chunk_id": doc.get("chunk_id"),
                        "similarity_score": doc.get("similarity_score"),
                        "specialty": doc.get("specialty"),
                    })
            except Exception:
                pass

        # Deduplicate citations
        seen = set()
        unique_citations = []
        for c in citations:
            key = (c.get("document_id"), c.get("chunk_id"))
            if key not in seen:
                seen.add(key)
                unique_citations.append(c)

        return {
            "final_answer": last_message.content if hasattr(last_message, "content") else str(last_message),
            "citations": unique_citations[:5],  # Limit to top 5
            "metadata": {
                "iterations": state.iteration_count,
                "tool_calls": len(state.tool_results),
            },
        }

    async def arun(
        self,
        message: str,
        user_id: UUID | None = None,
        conversation_id: UUID | None = None,
        organization_id: UUID | None = None,
        user_role: str = "patient",
    ) -> dict[str, Any]:
        """Run the agent with a user message."""
        initial_state = AgentState(
            messages=[HumanMessage(content=message)],
            user_id=user_id,
            user_role=user_role,
            organization_id=organization_id,
            conversation_id=conversation_id,
            agent_type="patient_assistant",
            max_iterations=self.config.max_iterations,
        )

        result = await self.graph.ainvoke(initial_state)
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
        user_role: str = "patient",
    ):
        """Stream agent responses."""
        initial_state = AgentState(
            messages=[HumanMessage(content=message)],
            user_id=user_id,
            user_role=user_role,
            organization_id=organization_id,
            conversation_id=conversation_id,
            agent_type="patient_assistant",
            max_iterations=self.config.max_iterations,
        )

        async for chunk in self.graph.astream(initial_state, stream_mode="values"):
            # Yield formatted messages for streaming
            last_msg = chunk["messages"][-1]
            if hasattr(last_msg, "content") and last_msg.content:
                yield AgentMessage(
                    type="text",
                    content=last_msg.content,
                    metadata={"node": list(chunk.keys())[0] if chunk else "unknown"},
                )

            # Yield tool calls
            if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
                for tc in last_msg.tool_calls:
                    yield AgentMessage(
                        type="tool_call",
                        tool_name=tc["name"],
                        tool_args=tc["args"],
                    )

        # Final formatted response
        final_state = await self.graph.ainvoke(initial_state)
        yield AgentMessage(
            type="done",
            content=final_state.get("final_answer", ""),
            metadata={
                "citations": final_state.get("citations", []),
                "iterations": final_state.get("metadata", {}).get("iterations", 0),
            },
        )


def create_patient_agent(config: AgentConfig | None = None) -> PatientAssistantAgent:
    """Factory function to create patient agent."""
    return PatientAssistantAgent(config)