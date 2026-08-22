import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend')))

from app.auth.jwt_utils import create_token, decode_token
from app.models.auth import AccountContext
from app.db.session_store import get_session, update_session
from app.models.context import ToolContext
from app.config import MOCK_ACCOUNTS

def test_jwt():
    print("Testing JWT...")
    acct = MOCK_ACCOUNTS["ACCT-001"]
    token = create_token("ACCT-001", acct["name"], acct["plan"])
    decoded = decode_token(token)
    assert decoded["account_id"] == "ACCT-001"
    ctx = AccountContext(**decoded)
    assert ctx.account_id == "ACCT-001"
    assert ctx.customer_name == "Northstar Logistics"
    assert ctx.plan == "Enterprise"
    print("JWT test passed.")

def test_session():
    print("Testing session store...")
    session = get_session("test_sess_1")
    assert not session["awaiting_confirmation"]
    update_session("test_sess_1", awaiting_confirmation=True, pending_action={"type": "cancel"})
    session2 = get_session("test_sess_1")
    assert session2["awaiting_confirmation"]
    assert session2["pending_action"]["type"] == "cancel"
    print("Session store test passed.")

def test_imports():
    from app.main import app
    print("FastAPI app imported successfully.")

if __name__ == '__main__':
    test_jwt()
    test_session()
    test_imports()
    print("All Phase 3 tests passed.")
