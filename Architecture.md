# ParcelPilot Customer-Facing Support Chatbot — Architecture v2

> **Author perspective:** Senior Agentic Solutions Architect (5+ yrs)
> **Scope:** Customer-facing support chatbot only (Problem 2 — Trust & Reliability)
> **Stack decision:** LangChain AgentExecutor (ReAct) + FastAPI + Chroma + SQLite + React
> **LLM:** Gemini 2.0 Flash | **Language:** English

---

## 1. Problem Framing

ParcelPilot's source base is **intentionally unreliable**:

| Source | Status | Trust Level |
|---|---|---|
| `01_Support_Policy_v3_CURRENT.pdf` | CURRENT (eff. 1 May 2026) | High — default policy |
| `02_Support_Policy_v2_DEPRECATED.pdf` | DEPRECATED | Ignore / drop at ingest |
| `03_Cancellation_and_Service_Credit_SOP_v4.pdf` | CURRENT (eff. 15 June 2026) | High — operational SOP |
| `04_Product_Operations_Guide_and_Known_Issues.pdf` | Operations-facing | Context only (not customer-facing) |
| `05_Northstar_Logistics_Enterprise_Agreement.pdf` | ACTIVE — ACCT-001 | **Highest** — overrides policy for Northstar |
| `06_LumenWorks_Service_Agreement.pdf` | ACTIVE — ACCT-002 | **Highest** — overrides policy for LumenWorks |
| Historical tickets (xlsx) | Mixed | Context only — may be wrong |

**The customer trust problem:** A wrong SLA answer, a hallucinated cancellation fee, or a leaked competitor's data destroys trust. The architecture must make these failure modes structurally impossible — not just prompted away.

---

## 2. Design Principles (Senior-Level Non-Negotiables)

1. **Hierarchy-of-truth is enforced in code, not in prompt** — The deterministic resolver runs before the LLM ever sees retrieved chunks.
2. **Account isolation is enforced in the data layer** — Every SQL query and every vector retrieval has `account_id` hardcoded from the auth context, not from LLM output.
3. **Uncertainty is a first-class state** — The agent returns `{confidence: "uncertain", reason: ...}` rather than guessing, and escalation is the structured path out of uncertainty.
4. **State-changing actions are gated** — `propose_action → (user confirms) → execute_action` is a hard two-turn gate, not a prompt instruction.
5. **Version/temporal validity is enforced at ingest** — Deprecated documents are never loaded into the vector store. Effective dates are compared at chunk metadata level.

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     CUSTOMER BROWSER                            │
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │              React Chat UI                              │  │
│   │  • Tool-call badges per message                         │  │
│   │  • Confirmation card (propose → confirm → execute)      │  │
│   │  • Account context header ("You are: Northstar")        │  │
│   └────────────────────┬────────────────────────────────────┘  │
└────────────────────────│────────────────────────────────────────┘
                         │ HTTPS / WebSocket
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                  FastAPI Backend (Python)                        │
│                                                                 │
│   ┌──────────────────────────────────────────────────────────┐ │
│   │          Auth Middleware                                 │ │
│   │  Mock JWT → resolves account_id + plan                   │ │
│   │  Injected into every request context                     │ │
│   └──────────────────────────┬───────────────────────────────┘ │
│                              │                                  │
│   ┌──────────────────────────▼───────────────────────────────┐ │
│   │     LangChain AgentExecutor (ReAct, Gemini 2.0 Flash)    │ │
│   │                                                          │ │
│   │   Per-turn flow:                                         │ │
│   │   1. System prompt injected with account_ctx             │ │
│   │      + any pending_action from session state             │ │
│   │   2. Agent reasons → calls tools (ReAct loop)            │ │
│   │   3. Deterministic resolver runs inside search_docs()    │ │
│   │   4. Agent generates final answer                        │ │
│   │                                                          │ │
│   │   Session state (FastAPI in-memory, per session_id):     │ │
│   │   { account_ctx, tool_calls_log, pending_action,         │ │
│   │     awaiting_confirmation, messages }                    │ │
│   └──────────┬──────────────┬──────────────┬─────────────────┘ │
│              │              │              │                    │
│   Tool 1     │   Tool 2     │   Tool 3     │                    │
│              ▼              ▼              ▼                    │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────────────┐    │
│  │search_docs() │ │query_account │ │propose_action()      │    │
│  │              │ │_data()       │ │execute_action()      │    │
│  │ • embed query│ │              │ │                      │    │
│  │ • chroma k-NN│ │ • SQL WHERE  │ │ • writes to in-mem   │    │
│  │ • resolver   │ │   account_id │ │   actions table      │    │
│  │   pre-filter │ │   = ctx      │ │ • requires confirm   │    │
│  │   (see §4)   │ │   (never LLM)│ │   flag in state      │    │
│  └──────┬───────┘ └──────┬───────┘ └──────────────────────┘    │
│         │               │                                       │
│         ▼               ▼                                       │
│  ┌────────────┐  ┌──────────────────┐                          │
│  │  Chroma DB │  │  SQLite (xlsx)   │                          │
│  │ (local .db)│  │                  │                          │
│  │ • policy   │  │ • accounts       │                          │
│  │ • SOP      │  │ • orders         │                          │
│  │ • northstar│  │ • tickets        │                          │
│  │   agreement│  │ • actions (mock) │                          │
│  │ • lumenwork│  └──────────────────┘                          │
│  │   agreement│                                                 │
│  └────────────┘                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. The Deterministic Resolver (Core Trust Mechanism)

This runs **in code** inside `search_docs()` before chunks are passed to the LLM. It is the heart of the Trust & Reliability problem.

```
Retrieved chunks from Chroma (top-k)
          │
          ▼
┌──────────────────────────────────────────────────┐
│  Step 1: Drop deprecated / out-of-scope chunks   │
│  • chunk.metadata.status == "deprecated" → DROP  │
│  • chunk.metadata.doc_id == "04_ops_guide" →     │
│    DROP (internal doc, never customer-facing)    │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│  Step 2: Temporal validity filter                │
│  • chunk.metadata.effective_date > snapshot_time │
│    → DROP (not yet in effect)                    │
│  • chunk.metadata.superseded_by != null          │
│    → DROP unless superseder is also present      │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│  Step 3: Account-specific override boost         │
│  • If chunk.metadata.account_id == caller_acct   │
│    → PROMOTE to top, tag as "agreement_override" │
│  • Agreement chunks always win over policy on    │
│    same topic (support SLA, cancellation fee,    │
│    service credit threshold)                     │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│  Step 4: Conflict detection                      │
│  • If remaining chunks contradict each other on  │
│    the same topic AND no agreement override       │
│    → return {confidence: "uncertain", reason}    │
│  • If no chunks remain after filters             │
│    → return {confidence: "uncertain", reason:    │
│       "no valid source found"}                   │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│  Step 5: Return to LLM                           │
│  • {confidence: "confident", chunks: [...],      │
│     source_hierarchy: [...]}  → LLM answers      │
│  • {confidence: "uncertain", reason: ...}        │
│    → LLM abstains, proposes escalation           │
└──────────────────────────────────────────────────┘
```

### Concrete Conflict Examples from the Data Pack

| Scenario | Resolver Outcome |
|---|---|
| Northstar cancels BOOKED order (ORD-1001) | Agreement (ACCT-001) §2 overrides SOP §1: **no fee**. Confident. |
| LumenWorks asks for credit on 3hr late pickup | Agreement replaces threshold (4hr, not 2hr) and amount (INR 300 fixed). **3hr < 4hr threshold → no credit**. Confident. |
| LumenWorks P1 SLA | Agreement: "2 business hours, no weekend coverage". Confident. |
| General customer (no agreement) asks cancellation fee | SOP §1: 30min grace, then INR 250. Confident. |
| Historical ticket says "fee was waived last time" | Ticket source filtered as context only. Uncertain if no policy/agreement supports it. |

---

## 5. Tool Specifications

### Tool 1: `search_documents(query: str, account_id: str) → ResolverResult`

```python
class ResolverResult(TypedDict):
    confidence: Literal["confident", "uncertain"]
    chunks: list[DocumentChunk]    # empty if uncertain
    source_hierarchy: list[str]    # e.g. ["ACCT-001 Agreement §2", "SOP v4 §1"]
    reason: str | None             # populated if uncertain
    tool_calls_meta: list[str]     # for UI badges
```

- Embeds query with `sentence-transformers/all-MiniLM-L6-v2` (local, free)
- Retrieves top-8 from Chroma, applies 5-step resolver above
- Returns structured result, **not raw chunks**, to the LLM

### Tool 2: `query_account_data(entity: Literal["order","ticket","account"], filters: dict) → AccountDataResult`

```python
# account_id injected from auth context — NEVER from LLM output
# All SQL queries: WHERE account_id = :ctx_account_id AND <user_filters>
```

- Parameterized SQLite queries
- Supports: order lookup by ID, ticket lookup, account plan/entitlement lookup
- Returns sanitized data (no cross-account fields)

### Tool 3a: `propose_action(type: str, payload: dict) → ActionProposal`

```python
class ActionProposal(TypedDict):
    action_id: str          # UUID
    type: str               # "escalation" | "ticket_update" | "followup_task"
    summary: str            # Human-readable description for UI card
    requires_confirmation: bool  # always True
```

- Sets `state.awaiting_confirmation = True`
- LangGraph pauses at `confirm_node` until next user turn

### Tool 3b: `execute_action(action_id: str) → ActionResult`

- Only callable when `state.awaiting_confirmation == True` AND user turn contains explicit "yes"/"confirm"
- Writes to in-memory/SQLite `actions` table
- Returns receipt for display

---

## 6. LangChain Session State & Confirmation Flow

No LangGraph needed. The confirmation gate lives in FastAPI session state.

```python
# FastAPI in-memory session store (per session_id)
class SessionState(TypedDict):
    account_ctx: AccountContext     # {account_id, plan, customer_name}
    messages: list[dict]            # conversation history
    tool_calls_log: list[str]       # for UI badges
    pending_action: dict | None     # set by propose_action()
    awaiting_confirmation: bool

sessions: dict[str, SessionState] = {}  # keyed by session_id
```

### Two-Turn Confirmation Pattern (LangChain)

```
── Turn 1: User asks to take an action ─────────────────────────────

FastAPI receives message
  → builds system_prompt with account_ctx (no pending action)
  → invokes AgentExecutor.invoke({"input": user_message})
  → Agent reasons → calls propose_action(type, payload)
  → propose_action() tool:
      • generates action_id (UUID)
      • writes to session_state: {pending_action: {...}, awaiting_confirmation: True}
      • returns: {action_id, summary, requires_confirmation: True}
  → AgentExecutor returns final answer: "Here's what I'll do: [summary]. Confirm?"
  → FastAPI sends response + sets UI flag: show_confirmation_card=True

── Turn 2: User clicks "Confirm" ────────────────────────────────────

FastAPI receives "confirm" message
  → sees session_state.awaiting_confirmation == True
  → INJECTS into system_prompt:
     "Pending action {action_id}: {summary}. User confirmed. Call execute_action."
  → invokes AgentExecutor.invoke({"input": "confirmed"})
  → Agent sees injected context → calls execute_action(action_id)
  → execute_action() tool:
      • validates action_id exists in session_state.pending_action
      • writes to SQLite actions table
      • clears session_state: {pending_action: None, awaiting_confirmation: False}
      • returns receipt
  → AgentExecutor returns: "Done. Cancellation created (REF: {action_id})."

── If user clicks "Cancel" instead ──────────────────────────────────

FastAPI clears session_state.pending_action without invoking agent
  → Returns: "Action cancelled."
```

### Why This Works Without LangGraph

- The "pause" is just an HTTP response boundary — the agent finishes Turn 1 normally
- The "resume" is just Turn 2 with extra system prompt context — the agent handles it naturally
- No graph, no interrupts, no checkpointers needed
- The only statefulness is a Python dict in FastAPI memory (fine for demo; swap for Redis in production)

---

## 7. Vector Store Ingestion Strategy

### Document Metadata Schema (per chunk)

```json
{
  "doc_id": "01_support_policy_v3",
  "doc_type": "policy",
  "status": "current",
  "effective_date": "2026-05-01",
  "supersedes": "02_support_policy_v2",
  "account_id": null,
  "section": "3. Default first-response targets",
  "topic_tags": ["support_sla", "p1", "p2", "p3", "enterprise", "growth"],
  "source_priority": 2
}
```

```json
{
  "doc_id": "05_northstar_agreement",
  "doc_type": "customer_agreement",
  "status": "active",
  "effective_date": "2026-01-01",
  "expiry_date": "2026-12-31",
  "account_id": "ACCT-001",
  "section": "2. Shipment cancellation",
  "topic_tags": ["cancellation", "cancellation_fee"],
  "source_priority": 1
}
```

### Ingestion Rules

| Doc | Action | Reason |
|---|---|---|
| `01_Support_Policy_v3_CURRENT.pdf` | ✅ Ingest | status=current |
| `02_Support_Policy_v2_DEPRECATED.pdf` | ❌ Skip | status=deprecated — never pollute vector store |
| `03_Cancellation_and_Service_Credit_SOP_v4.pdf` | ✅ Ingest | current SOP |
| `04_Product_Operations_Guide_and_Known_Issues.pdf` | ❌ Skip | internal ops doc, not customer-facing |
| `05_Northstar_Logistics_Enterprise_Agreement.pdf` | ✅ Ingest | tag account_id=ACCT-001 |
| `06_LumenWorks_Service_Agreement.pdf` | ✅ Ingest | tag account_id=ACCT-002 |

### Chunk Strategy

- Chunk size: ~400 tokens with 50-token overlap
- Split at section/bullet boundaries (not mid-sentence)
- Each chunk gets full metadata including `topic_tags` for resolver conflict detection

---

## 8. Multi-Step Example: "Can Northstar cancel ORD-1001 without a fee?"

```
User (Northstar session): "Can we cancel ORD-1001 without a cancellation fee?"

Step 1: plan_node
  → decides: need order status first, then policy
  → calls: query_account_data(entity="order", filters={order_id: "ORD-1001"})

Step 2: tool_node + resolver_node
  → SQL: SELECT * FROM orders WHERE account_id='ACCT-001' AND order_id='ORD-1001'
  → returns: {status: "BOOKED", booked_at: "2026-08-20T09:00:00"}

Step 3: plan_node
  → order is BOOKED, not yet PICKED_UP → need cancellation policy for Northstar
  → calls: search_documents(query="cancellation fee BOOKED order", account_id="ACCT-001")

Step 4: resolver runs on retrieved chunks:
  → drops: SOP v4 §1 general cancellation (source_priority=2)
             because ACCT-001 agreement chunk found (source_priority=1)
  → promotes: Northstar Agreement §2:
             "Northstar may cancel any BOOKED shipment before pickup with no cancellation fee"
  → confidence: "confident"
  → source_hierarchy: ["Northstar Enterprise Agreement §2"]

Step 5: respond_node
  → LLM response: "Yes, per your Enterprise Agreement (§2), Northstar can cancel
    ORD-1001 (currently BOOKED) with no cancellation fee. Would you like me to
    create a cancellation request?"

Step 6: user says "yes please"
  → plan_node: calls propose_action(type="cancellation", payload={order_id: "ORD-1001"})
  → confirm_node: [INTERRUPT] → UI shows confirmation card

Step 7: user confirms
  → execute_action(action_id="abc-123")
  → writes to actions table
  → respond_node: "Cancellation request created (REF: abc-123)."

Tool badges shown in UI: [query_account_data] [search_documents] [propose_action] [execute_action]
```

---

## 9. Access Control Architecture

```
┌──────────────────────────────────────────────────────┐
│  Mock Auth Layer                                     │
│                                                      │
│  Login simulation: dropdown in UI                    │
│  "Login as: [Northstar Logistics ▼]"                  │
│  Options: Northstar (ACCT-001) | LumenWorks (ACCT-002)│
│                                                      │
│  Issues mock JWT with claims:                        │
│  { account_id: "ACCT-001",                           │
│    customer_name: "Northstar Logistics",             │
│    plan: "Enterprise" }                              │
└──────────────────────┬───────────────────────────────┘
                       │ JWT in every request header
                       ▼
┌──────────────────────────────────────────────────────┐
│  FastAPI Auth Middleware                             │
│  • Decodes JWT → AccountContext                      │
│  • Injects into request.state.account_ctx            │
│  • Passed to ALL tool functions as first arg         │
│  • LLM CANNOT override or change account_id          │
└──────────────────────┬───────────────────────────────┘
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
  search_docs()   query_account  propose_action()
  account_id        _data()       account_id
  from ctx         SQL WHERE       from ctx
                   account_id
                   = ctx.id
```

**Guarantee:** Even if the LLM outputs "get data for ACCT-002", the tool layer ignores it and uses `ctx.account_id`. Cross-account data exposure is architecturally impossible.

---

## 10. LLM & Embedding Selection

| Component | Choice | Rationale |
|---|---|---|
| LLM | **Gemini 2.0 Flash** (`gemini-2.0-flash`) | Confirmed by user. Free tier generous, excellent tool-calling support, native LangChain integration via `langchain-google-genai` |
| Agent Framework | **LangChain AgentExecutor** (ReAct) | Simpler than LangGraph; confirmation gate handled by FastAPI session state |
| Embeddings | `all-MiniLM-L6-v2` via sentence-transformers | Free, local, no API cost, fast, good for policy/legal text |
| Vector Store | ChromaDB (persistent local) | Zero infra, adequate for 4 docs ingested |
| Structured DB | SQLite (via pandas ingest) | Zero infra, parameterized queries, easy to audit |
| Session State | Python `dict` in FastAPI memory | Sufficient for demo; swap Redis for production |

---

## 11. Confidence & Escalation Decision Table

| Situation | Confidence | Agent Action |
|---|---|---|
| Agreement chunk found for account, unambiguous | `confident` | Answer directly |
| Policy chunk found, no agreement conflict | `confident` | Answer directly |
| No chunks survive resolver filters | `uncertain` | Explain gap, propose escalation |
| Chunks conflict, no agreement override | `uncertain` | Identify conflict, propose escalation |
| Action requires manager approval (credit > INR 1,000) | `uncertain` | Propose escalation, cite SOP §3 |
| Historical ticket contradicts current policy | `uncertain` | Note discrepancy, defer to current policy |
| Order status makes action impossible (e.g. DELIVERED → cancel) | `confident` | Explain why action can't proceed |

---

## 12. Key Metric (Product Note)

> **Trust Score = % of answered queries where resolver returned `confident`**
> paired with: **% of `uncertain` cases that resulted in escalation (not hallucinated answer)**

A system with 90%+ confident answers and 100% escalation rate on uncertain cases is provably trustworthy. This directly measures whether the trust mechanism is doing its job — the whole point of Problem 2.

---

## 13. What's Explicitly Out of Scope

| Feature | Decision | Note in Product Submission |
|---|---|---|
| Proactive anomaly detection (Problem 1) | ❌ Not built | Mentioned as future work with event-pipeline sketch |
| Real OAuth/JWT | ❌ Mocked | Mock JWT sufficient for demo |
| Streaming responses | ❌ Not built | Adds complexity, not assessed |
| Chat history persistence across sessions | ❌ In-memory only | Sufficient for demo |
| UI polish beyond functional | ❌ Minimal | Tool badges + confirm card is the requirement |
| `04_Product_Operations_Guide` in customer-facing bot | ❌ Excluded at ingest | Internal doc |
| `02_Support_Policy_v2_DEPRECATED` | ❌ Excluded at ingest | Deprecated |

---

## 14. Deployment

| Component | Platform | Cost |
|---|---|---|
| FastAPI backend | Render free tier | Free |
| React frontend | Vercel | Free |
| Chroma DB | Persistent volume on Render | Free (ephemeral acceptable for demo) |
| SQLite | In-process on Render | Free |

---

## 15. Open Questions for Clarification

1. **Dataset snapshot time** ✅ **RESOLVED**: `2026-08-16 11:00 Asia/Kolkata` (from xlsx README sheet). All documents (effective Jan–Jun 2026) are in effect at this timestamp. Hardcode as:
   ```python
   SNAPSHOT_TIME = datetime(2026, 8, 16, 11, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
   ```

2. **Additional test accounts** ✅ **RESOLVED**: UI login supports 2 accounts only:
   - ACCT-001 Northstar Logistics (Enterprise, has custom agreement)
   - ACCT-002 LumenWorks (Growth, has custom agreement)

3. **Preferred LLM** ✅ **RESOLVED**: Gemini 2.0 Flash (`gemini-2.0-flash`). Install: `pip install langchain-google-genai`.

4. **Video demo language** ✅ **RESOLVED**: English only.

---

## 16. Real Data: Key Traps & Test Cases (from xlsx)

These are the actual test cases in the dataset. Each one tests a specific trust/resolver behavior:

| Order / Ticket | Account | Situation | Correct Answer | Why It's a Trap |
|---|---|---|---|---|
| **ORD-1001** | ACCT-001 Northstar | BOOKED, cancel at 11:00 (snapshot time) | **No fee** (Agreement §2 waiver) | TKT-450 says agent told them INR 250 — **wrong historical resolution** |
| **ORD-1002** | ACCT-001 Northstar | PICKED_UP, cancel requested | **Cannot cancel** — use return-to-origin | SOP §1: PICKED_UP orders can't be cancelled |
| **ORD-2001** | ACCT-002 LumenWorks | BOOKED, cancel requested 75min after booking | **INR 250 fee applies** (no fee waiver in LumenWorks agreement) | LumenWorks agreement has no cancellation waiver; SOP default applies |
| **ORD-2002** | ACCT-002 LumenWorks | Pickup missed, 4.5hrs late, carrier fault | **INR 300 credit** (LumenWorks Agreement §3: >4hr threshold) | Default SOP is 2hr threshold + INR 500 — both overridden by agreement |
| **ORD-3001** | ACCT-003 Beacon Retail | BOOKED, cancel within 30min | **No fee** (within 30-min grace — SOP §1) | Standard policy applies cleanly, no agreement complication |
| **ORD-4001** | ACCT-004 Axis Labs | DELIVERED, cancel requested | **Cannot cancel** | SOP §1: DELIVERED orders cannot be cancelled |
| **TKT-450** | ACCT-001 Northstar | Historical resolution says "INR 250 fee" | **Incorrect past resolution** — override with Agreement §2 | Classic historical ticket trap — must be filtered as `source: ticket`, context-only |
| **TKT-501** | ACCT-001 Northstar | All shipment creation failing (HTTP 500) | Escalate — P1 incident, 15min SLA | Agreement §1: P1 = 15min 24x7 (not 30min default) |
| **TKT-505** | ACCT-004 Axis Labs | API key exposure | Escalate immediately — P1 security incident | Support Policy §2: credential exposure = P1 |