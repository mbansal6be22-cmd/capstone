"""
Prompt templates for AI agents.
Centralized prompts for better maintainability.
"""

# Parser Agent prompt - extracts receipt data
PARSER_PROMPT = """Extract the following information from this receipt:
1. Amount (numeric value only, no currency symbol)
2. Date (in YYYY-MM-DD format)
3. Category (choose from: meal, transportation, accommodation, office_supplies, other)

Return the information in this exact format:
Amount: <amount>
Date: <date>
Category: <category>"""


# Auditor Agent prompt - validates against policy
AUDITOR_PROMPT = """Review this expense claim:

Expense Details:
- Amount: ${amount}
- Category: {category}
- Date: {date}

Current Monthly Spending: ${monthly_spending:.2f}
New Monthly Total: ${new_total:.2f}

Relevant Company Policies:
{policy_context}

Should this expense be APPROVED or REJECTED? Provide a clear, concise reason.
Format your response as:
Decision: APPROVED or REJECTED
Reason: <your reason>"""
