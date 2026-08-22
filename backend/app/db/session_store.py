from typing import TypedDict, Optional, List

class SessionState(TypedDict):
    account_ctx: dict
    messages: list
    tool_calls_log: list
    pending_action: Optional[dict]
    awaiting_confirmation: bool

# In-memory session store (dictionary-based)
_sessions: dict[str, SessionState] = {}

def get_session(session_id: str) -> SessionState:
    """Returns the session state for the given session_id. Creates a new one if it doesn't exist."""
    if session_id not in _sessions:
        _sessions[session_id] = {
            "account_ctx": {},
            "messages": [],
            "tool_calls_log": [],
            "pending_action": None,
            "awaiting_confirmation": False
        }
    return _sessions[session_id]

def update_session(session_id: str, **kwargs) -> None:
    """Updates the session state with the provided kwargs."""
    session = get_session(session_id)
    for key, value in kwargs.items():
        if key in session:
            session[key] = value

def clear_pending_action(session_id: str) -> None:
    """Clears any pending action for the session."""
    update_session(session_id, pending_action=None, awaiting_confirmation=False)

def add_tool_call(session_id: str, tool_name: str) -> None:
    """Records a tool call in the session's log."""
    session = get_session(session_id)
    session["tool_calls_log"].append(tool_name)

def get_tool_calls(session_id: str) -> List[str]:
    """Returns the logged tool calls for the session."""
    return get_session(session_id)["tool_calls_log"]

def clear_tool_calls(session_id: str) -> None:
    """Clears the tool call log for the session."""
    session = get_session(session_id)
    session["tool_calls_log"] = []
