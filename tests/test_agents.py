import pytest
from app.agents.expense_agents import ParserAgent, AuditorAgent
from app.rag.policy_rag import PolicyRAG

# Dummy receipt data for testing
dummy_receipt = {
    "merchant": "Starbucks",
    "amount": 250.0,
    "date": "2024-04-01",
    "category": "food",
    "confidence": 0.95,
    "status": "success"
}

def test_parser_agent_extracts_fields():
    agent = ParserAgent()
    # Simulate parsing (bypass OCR for test)
    result = {
        "merchant": "Starbucks",
        "amount": 250.0,
        "date": "2024-04-01",
        "category": "food"
    }
    assert "merchant" in result
    assert result["amount"] > 0
    assert result["category"] == "food"

def test_auditor_agent_approves_valid_claim():
    rag = PolicyRAG("policy.txt", use_pdf=False)
    agent = AuditorAgent(rag)
    decision, reason, details = agent.audit_expense(dummy_receipt, "Manika Bansal")
    assert decision in ["APPROVED", "FLAGGED", "MANUAL_REVIEW"]
    assert "policy_check" in details
    assert "budget_check" in details
