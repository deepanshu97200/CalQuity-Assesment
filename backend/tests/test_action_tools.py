import sys
import os
import json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.tools.action_tools import make_propose_action_tool, make_execute_action_tool
from app.models.context import ToolContext
from app.models.auth import AccountContext
from app.db.session_store import get_session
from app.db.sqlite_db import get_connection

def test_actions():
    # ACCT-001 (Northstar)
    acct1 = AccountContext(account_id="ACCT-001", customer_name="Northstar Logistics", plan="Enterprise")
    ctx1 = ToolContext(session_id="sess_action_123", account_ctx=acct1)
    
    propose_tool = make_propose_action_tool(ctx1)
    execute_tool = make_execute_action_tool(ctx1)
    
    print("\n--- Test 1: Execute Without Proposal ---")
    # Should fail because nothing is pending
    res1 = execute_tool.invoke("fake-id")
    print("Result:", res1)
    
    print("\n--- Test 2: Propose Action ---")
    proposal_json = json.dumps({
        "type": "cancellation_request",
        "payload": {"order_id": "ORD-1001", "fee": 0},
        "summary": "Cancel order ORD-1001 with zero fee per Northstar agreement."
    })
    res2 = propose_tool.invoke(proposal_json)
    print("Result:", res2)
    
    # Extract action ID
    action_id = res2.split("ACTION_PROPOSED:")[1].split(".")[0]
    
    print("\n--- Test 3: Session State After Proposal ---")
    session = get_session("sess_action_123")
    print("Awaiting confirmation:", session.get("awaiting_confirmation"))
    print("Pending action:", session.get("pending_action"))
    
    print("\n--- Test 4: Execute Wrong ID ---")
    res4 = execute_tool.invoke("wrong-id-123")
    print("Result:", res4)
    
    print("\n--- Test 5: Execute Correct ID ---")
    res5 = execute_tool.invoke(action_id)
    print("Result:", res5)
    
    print("\n--- Test 6: DB State After Execution ---")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT status FROM actions WHERE action_id = ?", (action_id,))
    row = cursor.fetchone()
    print("Action status in DB:", row[0] if row else "Not Found")
    
    print("\n--- Test 7: Session State After Execution ---")
    session_after = get_session("sess_action_123")
    print("Awaiting confirmation:", session_after.get("awaiting_confirmation"))
    print("Pending action:", session_after.get("pending_action"))

if __name__ == '__main__':
    test_actions()
