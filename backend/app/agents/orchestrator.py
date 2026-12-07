"""Orchestrator agent for routing to specialized agents."""

from typing import Any, Literal
from uuid import UUID

from langchain_aws import ChatBedrock
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END

from app.agents.state import AgentState, AgentConfig, AgentMessage
from app.agents.patient_agent import PatientAssistantAgent, create_patient_agent
from app.core.config import settings


# System prompt for orchestrator
ORCHESTRATOR_SYSTEM_PROMPT = """You are the central orchestrator for a multi-agent healthcare AI system.
Your role is to analyze user requests and route them to the appropriate specialized agent.

Available agents:
1. patient_assistant - For patient-facing health information, education, appointment prep, medication questions
2. doctor_assistant - For clinical knowledge retrieval, literature search, clinical workflow support (doctors only)
3. hospital_assistant - For hospital operations, administrative workflows, staff management (hospital admins only)
4. document_intelligence - For document processing, extraction, summarization

Routing rules:
- Patients (role=patient) → patient_assistant
- Doctors (role=doctor) → doctor_assistant for clinical queries, patient_assistant for general
- Hospital admins (role=hospital_admin) → hospital_assistant for admin queries
- Document upload/processing requests → document_intelligence
- General health questions → patient_assistant

Always consider the user's role and the nature of the query when routing."""


class OrchestratorAgent:
    """Central orchestrator that routes to specialized agents."""

    def __init__(self, config: AgentConfig | None = None):
        self.config = config or AgentConfig()
        self.llm = self._create_llm()
        self.agents = {}
        self.graph = self._build_graph()

    def _create_llm(self) -> ChatBedrock:
        """Create Bedrock LLM instance for routing decisions."""
        return ChatBedrock(
            model_id=settings.LLM_MODEL_ID or "anthropic.claude-3-5-sonnet-20241022-v2:0",
            model_kwargs={
                "temperature": 0.1,  # Low temp for consistent routing
                "max_tokens": 1024,
            },
            region_name=settings.AWS_REGION,
        )

    def _get_agent(self, agent_type: str) -> Any:
        """Get or create agent instance."""
        if agent_type not in self.agents:
            if agent_type == "patient_assistant":
                self.agents[agent_type] = create_patient_agent(self.config)
            elif agent_type == "doctor_assistant":
                # TODO: Implement doctor agent
                self.agents[agent_type] = create_patient_agent(self.config)  # Placeholder
            elif agent_type == "hospital_assistant":
                # TODO: Implement hospital agent
                self.agents[agent_type] = create_patient_agent(self.config)  # Placeholder
            elif agent_type == "document_intelligence":
                # TODO: Implement document agent
                self.agents[agent_type] = create_patient_agent(self.config)  # Placeholder
            else:
                self.agents[agent_type] = create_patient_agent(self.config)
        return self.agents[agent_type]

    def _build_graph(self) -> StateGraph:
        """Build the orchestrator workflow."""
        workflow = StateGraph(AgentState)

        workflow.add_node("route", self._route_request)
        workflow.add_node("execute_agent", self._execute_agent)
        workflow.add_node("format_response", self._format_response)

        workflow.set_entry_point("route")
        workflow.add_edge("route", "execute_agent")
        workflow.add_edge("execute_agent", "format_response")
        workflow.add_edge("format_response", END)

        return workflow.compile()

    async def _route_request(self, state: AgentState) -> dict[str, Any]:
        """Analyze request and determine which agent to use."""
        user_role = state.user_role or "patient"
        last_message = state["messages"][-1]
        query = last_message.content if hasattr(last_message, "content") else str(last_message)

        # Simple rule-based routing (can be enhanced with LLM-based routing)
        agent_type = self._determine_agent(user_role, query)

        state.current_agent = agent_type
        state.agent_type = agent_type

        return {"current_agent": agent_type, "agent_type": agent_type}

    def _determine_agent(self, user_role: str, query: str) -> str:
        """Determine which agent should handle the request."""
        query_lower = query.lower()

        # Document processing keywords
        doc_keywords = ["upload", "document", "pdf", "extract", "summarize document", "process file"]
        if any(kw in query_lower for kw in doc_keywords):
            return "document_intelligence"

        # Role-based routing
        if user_role == "doctor":
            clinical_keywords = ["diagnosis", "treatment", "clinical", "guideline", "protocol",
                                "differential", "pathology", "pharmacology", "contraindication"]
            if any(kw in query_lower for kw in clinical_keywords):
                return "doctor_assistant"
            return "patient_assistant"

        elif user_role == "hospital_admin":
            admin_keywords = ["staff", "schedule", "bed", "capacity", "billing", "report",
                             "operation", "administrative", "workflow", "department"]
            if any(kw in query_lower for kw in admin_keywords):
                return "hospital_assistant"
            return "patient_assistant"

        # Default to patient assistant
        return "patient_assistant"

    async def _execute_agent(self, state: AgentState) -> dict[str, Any]:
        """Execute the selected agent."""
        agent_type = state.current_agent or "patient_assistant"
        agent = self._get_agent(agent_type)

        # Get the last user message
        last_message = state["messages"][-1]
        query = last_message.content if hasattr(last_message, "content") else str(last_message)

        # Run the agent
        result = await agent.arun(
            message=query,
            user_id=state.user_id,
            conversation_id=state.conversation_id,
            organization_id=state.organization_id,
            user_role=state.user_role,
        )

        return {
            "final_answer": result.get("answer", ""),
            "citations": result.get("citations", []),
            "metadata": {
                **result.get("metadata", {}),
                "routed_agent": agent_type,
            },
        }

    async def _format_response(self, state: AgentState) -> dict[str, Any]:
        """Format final orchestrator response."""
        return {
            "final_answer": state.final_answer,
            "citations": state.citations,
            "metadata": state.metadata,
        }

    async def arun(
        self,
        message: str,
        user_id: UUID | None = None,
        conversation_id: UUID | None = None,
        organization_id: UUID | None = None,
        user_role: str = "patient",
    ) -> dict[str, Any]:
        """Run the orchestrator with a user message."""
        initial_state = AgentState(
            messages=[HumanMessage(content=message)],
            user_id=user_id,
            user_role=user_role,
            organization_id=organization_id,
            conversation_id=conversation_id,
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
        """Stream orchestrator responses."""
        initial_state = AgentState(
            messages=[HumanMessage(content=message)],
            user_id=user_id,
            user_role=user_role,
            organization_id=organization_id,
            conversation_id=conversation_id,
            max_iterations=self.config.max_iterations,
        )

        # First, determine routing
        routing_state = await self._route_request(initial_state)
        agent_type = routing_state.get("current_agent", "patient_assistant")

        yield AgentMessage(
            type="metadata",
            content=f"Routing to {agent_type}...",
            metadata={"routed_agent": agent_type},
        )

        # Then stream from the selected agent
        agent = self._get_agent(agent_type)
        async for chunk in agent.astream(
            message=message,
            user_id=user_id,
            conversation_id=conversation_id,
            organization_id=organization_id,
            user_role=user_role,
        ):
            yield chunk


def create_orchestrator(config: AgentConfig | None = None) -> OrchestratorAgent:
    """Factory function to create orchestrator agent."""
    return OrchestratorAgent(config)