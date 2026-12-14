import asyncio

from langchain_core.messages import HumanMessage
from app.services.llm_provider import create_chat_model
from app.agents.tools.rag_tool import retrieve_medical_knowledge


async def main():
    print("Initializing Ollama...")
    llm = create_chat_model(temperature=0.1, max_tokens=512)

    print("Binding RAG tool...")
    llm_with_tools = llm.bind_tools([retrieve_medical_knowledge])

    print("Sending test request...")
    response = await llm_with_tools.ainvoke([
        HumanMessage(
            content=(
                "Use the retrieve_medical_knowledge tool to find "
                "the synthetic patient health record."
            )
        )
    ])

    print("\nCONTENT:", response.content)
    print("\nTOOL CALLS:", response.tool_calls)


if __name__ == "__main__":
    asyncio.run(main())
