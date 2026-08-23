import sys
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models.auth import AccountContext
from app.agent.runner import run_agent
from app.db.sqlite_db import get_connection
from app.db.session_store import get_session

async def test_full_agent_flow():
    # Setup test account: Northstar Logistics
    acct = AccountContext(account_id="ACCT-001", customer_name="Northstar Logistics", plan="Enterprise")
    session_id = "sess_agent_test_1"
    
    print("\n=== TURN 1: User asks to cancel ORD-1001 ===")
    user_msg_1 = "Hi, I need to cancel order ORD-1001."
    res1 = await run_agent(session_id, user_msg_1, acct)
    
    print("Agent Answer:")
    print(res1["answer"])
    print("\nTool Calls:", res1["tool_calls"])
    print("Show Confirmation Card:", res1["show_confirmation_card"])
    print("Pending Action:", res1["pending_action"])
    
    # If the agent correctly proposed an action, we simulate user confirmation
    if res1["show_confirmation_card"] and res1["pending_action"]:
        action_id = res1["pending_action"]["action_id"]
        
        print("\n=== TURN 2: User confirms the action ===")
        user_msg_2 = "Yes, I approve the cancellation."
        res2 = await run_agent(session_id, user_msg_2, acct)
        
        print("Agent Answer:")
        print(res2["answer"])
        print("\nTool Calls:", res2["tool_calls"])
        
        # Verify DB
        print("\n=== Verify Database Status ===")
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT status FROM actions WHERE action_id = ?", (action_id,))
        row = c.fetchone()
        print("Action Status in DB:", row[0] if row else "Not Found")
    else:
        print("\nAgent failed to propose an action in Turn 1!")

if __name__ == '__main__':
    asyncio.run(test_full_agent_flow())
