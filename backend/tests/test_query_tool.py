import sys
import os
import json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.tools.query_account_data import make_query_account_data_tool
from app.models.context import ToolContext
from app.models.auth import AccountContext

def test_query():
    # ACCT-001 (Northstar)
    acct1 = AccountContext(account_id="ACCT-001", customer_name="Northstar Logistics", plan="Enterprise")
    ctx1 = ToolContext(session_id="sess_123", account_ctx=acct1)
    tool1 = make_query_account_data_tool(ctx1)
    
    print("\n--- Test 1: Valid Query (ORD-1001 for ACCT-001) ---")
    query_json = json.dumps({"entity": "order", "filters": {"order_id": "ORD-1001"}})
    res1 = tool1.invoke(query_json)
    print(res1)
    
    print("\n--- Test 2: Cross-Account Isolation (ORD-2001 for ACCT-001) ---")
    # ORD-2001 actually belongs to ACCT-002, so this should return empty!
    query_json_cross = json.dumps({"entity": "order", "filters": {"order_id": "ORD-2001"}})
    res2 = tool1.invoke(query_json_cross)
    print(res2)
    
    print("\n--- Test 3: SQL Injection Attempt ---")
    # Try to bypass account isolation using a filter key injection
    query_json_sqli = json.dumps({"entity": "order", "filters": {"order_id = 'ORD-2001' OR 1": "1"}})
    res3 = tool1.invoke(query_json_sqli)
    print(res3)
    
    print("\n--- Test 4: Query Ticket Data ---")
    query_json_ticket = json.dumps({"entity": "ticket", "filters": {"ticket_id": "TKT-450"}})
    res4 = tool1.invoke(query_json_ticket)
    print(res4)

if __name__ == '__main__':
    test_query()
