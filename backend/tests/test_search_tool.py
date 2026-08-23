import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.tools.search_documents import make_search_documents_tool
from app.models.context import ToolContext
from app.models.auth import AccountContext

def test_search():
    # Simulate a request from Northstar Logistics
    acct = AccountContext(account_id="ACCT-001", customer_name="Northstar Logistics", plan="Enterprise")
    ctx = ToolContext(session_id="sess_123", account_ctx=acct)
    
    tool = make_search_documents_tool(ctx)
    
    print("\n--- Test 1: Northstar Cancellation Query ---")
    res1 = tool.invoke("What is the cancellation fee?")
    print(res1.encode("ascii", "ignore").decode("ascii"))
    
    print("\n--- Test 2: Unknown Query ---")
    res2 = tool.invoke("What is the recipe for chocolate cake?")
    print(res2.encode("ascii", "ignore").decode("ascii"))

if __name__ == '__main__':
    test_search()
