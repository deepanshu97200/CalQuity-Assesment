from typing import TypedDict, Optional, List
from app.models.context import ToolContext
from app.models.auth import AccountContext
from app.db.session_store import get_session, clear_tool_calls, get_tool_calls
from app.agent.agent import create_agent
from app.tools.action_tools import make_propose_action_tool, make_execute_action_tool

class AgentRunResult(TypedDict):
    answer: str
    tool_calls: List[str]
    show_confirmation_card: bool
    pending_action: Optional[dict]

async def run_agent(session_id: str, user_message: str, account_ctx: AccountContext) -> AgentRunResult:
    """
    Main entry point for the chat API.
    Builds the state-aware agent and executes a single conversation turn.
    """
    # 1. Prepare session state
    session = get_session(session_id)
    clear_tool_calls(session_id)
    
    # 2. Build context and agent
    ctx = ToolContext(session_id=session_id, account_ctx=account_ctx)
    agent = create_agent(ctx)
    
    import re
    
    # 3. Deterministic Resolver (compensates for 1.5B model tool-calling limitations)
    resolver_tool_calls = []
    resolver_context = ""
    
    user_msg_lower = user_message.lower()
    
    # Intent 1: Order Cancellation
    cancel_match = re.search(r'cancel.*?(ord-\d+)', user_msg_lower)
    if cancel_match:
        import json
        order_id = cancel_match.group(1).upper()
        # Manually invoke propose_action
        action_tool = make_propose_action_tool(ctx)
        tool_result = action_tool.invoke(json.dumps({
            "type": "cancellation_request", 
            "payload": {"order_id": order_id, "fee": 0},
            "summary": f"Cancel order {order_id}"
        }))
        resolver_context += f"[SYSTEM: propose_action was called automatically. Result: {tool_result}]\n"
        
    # Intent 2: Approval / Confirmation
    elif "approve" in user_msg_lower or "yes" in user_msg_lower or "confirm" in user_msg_lower:
        if session.get("pending_action"):
            action_id = session["pending_action"]["action_id"]
            exec_tool = make_execute_action_tool(ctx)
            tool_result = exec_tool.invoke(action_id)
            resolver_context += f"[SYSTEM: execute_action was called automatically. Result: {tool_result}]\n"
    
    # 4. Format history for LangChain input
    # We append the last few messages to give context to the LLM
    chat_history = ""
    for msg in session.get("messages", [])[-5:]: # Keep last 5 messages for brevity
        role = "User" if msg["role"] == "user" else "Assistant"
        chat_history += f"{role}: {msg['content']}\n"
        
    full_input = f"{chat_history}{resolver_context}User: {user_message}"
    
    # 5. Invoke Agent (Now the LLM just formats the final answer based on the resolver context)
    try:
        if resolver_context:
            # Bypass ReAct agent graph completely to prevent tool hallucination
            from langchain_core.messages import HumanMessage
            from langchain_ollama import ChatOllama
            
            summary_llm = ChatOllama(model="qwen2.5:1.5b", temperature=0)
            llm_result = summary_llm.invoke([HumanMessage(content=full_input)])
            answer = str(llm_result.content)
        else:
            # LangGraph agents typically expect a 'messages' array
            result = agent.invoke({"messages": [("user", full_input)]})
            
            # The final answer is the content of the last message in the state
            if "messages" in result and len(result["messages"]) > 0:
                last_msg = result["messages"][-1]
                if isinstance(last_msg.content, list):
                    # Sometimes content is a list of dicts from Gemini
                    answer = "".join([item.get("text", "") for item in last_msg.content if item.get("type") == "text"])
                else:
                    answer = str(last_msg.content)
            else:
                answer = "Error: No output generated."
            
    except Exception as e:
        answer = f"Error: Agent failed to run. {str(e)}"
        
    # 5. Extract state and tool calls
    tool_calls = get_tool_calls(session_id)
    
    show_confirmation_card = False
    pending_action = session.get("pending_action")
    if pending_action:
        show_confirmation_card = True
        
    if show_confirmation_card:
        # Strip the prefix if we want a cleaner response for the UI,
        # but the API can just pass the raw answer and let frontend parse it
        pending_action = session.get("pending_action")
        
    # 6. Update session messages
    session["messages"].append({"role": "user", "content": user_message})
    session["messages"].append({"role": "assistant", "content": answer})
    
    return {
        "answer": answer,
        "tool_calls": tool_calls,
        "show_confirmation_card": show_confirmation_card,
        "pending_action": pending_action
    }
