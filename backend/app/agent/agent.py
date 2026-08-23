from langchain_ollama import ChatOllama
from langchain.agents import create_agent as langchain_create_agent
from app.models.context import ToolContext
from app.tools.search_documents import make_search_documents_tool
from app.tools.query_account_data import make_query_account_data_tool
from app.tools.action_tools import make_propose_action_tool, make_execute_action_tool
from app.agent.prompt import build_system_prompt

def create_agent(ctx: ToolContext):
    """Creates the LangChain Agent for a specific tool context."""
    
    llm = ChatOllama(
        model="qwen2.5:1.5b",
        temperature=0
    )
    
    tools = [
        make_search_documents_tool(ctx),
        make_query_account_data_tool(ctx),
        make_propose_action_tool(ctx),
        make_execute_action_tool(ctx)
    ]
    
    system_prompt = build_system_prompt(ctx)
    
    return langchain_create_agent(
        model=llm,
        tools=tools,
        system_prompt=system_prompt
    )

