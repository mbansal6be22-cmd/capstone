"""
Auditor Agent - Validates expenses against company policy.
Uses RAG system to retrieve relevant policies and GPT to make decisions.
"""

from typing import Dict
from openai import OpenAI
from app.rag import PolicyRAG
from app.db import get_monthly_spending
from app.prompts.templates import AUDITOR_PROMPT


class AuditorAgent:
    """
    Agent responsible for auditing expense claims.
    Checks policy compliance and budget limits using RAG + GPT.
    """
    
    def __init__(self, rag_system: PolicyRAG, openai_client: OpenAI):
        """
        Initialize Auditor Agent.
        
        Args:
            rag_system: PolicyRAG instance for retrieving policies
            openai_client: OpenAI client instance
        """
        self.rag = rag_system
        self.client = openai_client
    
    def audit_expense(self, receipt_data: Dict, employee_id: int) -> Dict:
        """
        Audit an expense claim against company policies.
        
        Args:
            receipt_data: Parsed receipt data (amount, date, category)
            employee_id: ID of employee making the claim
        
        Returns:
            Dictionary with status, reason, and budget info
        """
        amount = receipt_data['amount']
        category = receipt_data['category']
        date_str = receipt_data['date']
        
        # Step 1: Retrieve relevant policy sections using RAG (FIX #1: Use INR)
        query = f"Policy for {category} expenses, amount ₹{amount} INR"
        relevant_policies = self.rag.retrieve_relevant_policies(query)
        policy_context = "\n\n".join(relevant_policies)
        
        # Step 2: Check monthly spending
        monthly_spending = get_monthly_spending(employee_id)
        new_total = monthly_spending + amount
        
        # Step 3: Use GPT to make final decision based on policies
        decision_prompt = AUDITOR_PROMPT.format(
            amount=amount,
            category=category,
            date=date_str,
            monthly_spending=monthly_spending,
            new_total=new_total,
            policy_context=policy_context
        )
        
        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expense auditor. Review expense claims against company policy."
                },
                {
                    "role": "user",
                    "content": decision_prompt
                }
            ],
            max_tokens=150
        )
        
        # Step 4: Parse decision
        content = response.choices[0].message.content
        decision_data = self._parse_decision(content)
        
        # Add budget information
        decision_data['monthly_spending'] = monthly_spending
        decision_data['new_monthly_total'] = new_total
        
        return decision_data
    
    def _parse_decision(self, content: str) -> Dict:
        """
        Parse GPT decision response.
        
        Args:
            content: Raw GPT response text
        
        Returns:
            Dictionary with status and reason
        """
        decision = "rejected"
        reason = "Unable to determine"
        
        for line in content.split('\n'):
            if 'Decision:' in line:
                if 'APPROVED' in line.upper():
                    decision = "approved"
                else:
                    decision = "rejected"
            
            elif 'Reason:' in line:
                reason = line.split('Reason:')[1].strip()
        
        return {
            "status": decision,
            "reason": reason
        }
