"""
Enhanced Auditor Agent with Function Calling and MCP
"""
from typing import Dict, Any, List, Optional
import json
import os
from groq import Groq
from dotenv import load_dotenv

from app.rag import PolicyRAG
from app.tools.function_calls import ExpenseTools
from app.mcp import mcp_manager

load_dotenv()

class EnhancedAuditorAgent:
    """Auditor agent with function calling and MCP support"""
    
    def __init__(self, rag_system: PolicyRAG, session_id: str = "default"):
        self.rag = rag_system
        self.session_id = session_id
        self.context = mcp_manager.get_or_create_context(session_id)
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.tools = ExpenseTools()
    
    def audit_with_function_calling(
        self,
        receipt_data: Dict,
        employee_name: str,
        claims_data: List[Dict]
    ) -> Dict[str, Any]:
        """
        Audit expense with function calling enabled
        LLM can call functions to check budget, policy, history, etc.
        """
        
        # Initial user message
        user_message = f"""
Audit this expense claim:
- Employee: {employee_name}
- Amount: ₹{receipt_data.get('amount', 0)}
- Category: {receipt_data.get('category', 'other')}
- Merchant: {receipt_data.get('merchant', 'Unknown')}
- Date: {receipt_data.get('date', 'Unknown')}

Use available functions to check:
1. Budget status for this employee and category
2. Policy limits for this category and amount
3. Duplicate claims
4. Spending history

Then make a decision: APPROVED, REJECTED, or MANUAL_REVIEW with detailed reasoning.
"""
        
        # Add to MCP context
        self.context.add_message("user", user_message)
        
        # Initial LLM call with function definitions
        messages = [
            {
                "role": "system",
                "content": "You are an expense auditor. You have access to functions to check budgets, policies, and claim history. Use these functions to make informed decisions."
            }
        ] + self.context.get_messages_for_llm()
        
        max_iterations = 5  # Prevent infinite loops
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            
            try:
                # Call LLM with tools
                response = self.client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=messages,
                    tools=self.tools.get_function_definitions(),
                    tool_choice="auto",
                    temperature=0
                )
                
                assistant_message = response.choices[0].message
                
                # Check if LLM wants to call a function
                if assistant_message.tool_calls:
                    # LLM wants to call one or more functions
                    self.context.add_message(
                        "assistant",
                        assistant_message.content or "",
                        {"tool_calls": [tc.model_dump() for tc in assistant_message.tool_calls]}
                    )
                    
                    # Execute each function call
                    for tool_call in assistant_message.tool_calls:
                        function_name = tool_call.function.name
                        function_args = json.loads(tool_call.function.arguments)
                        
                        print(f"[FUNCTION CALL] {function_name}({function_args})")
                        
                        # Execute the function
                        function_result = self.tools.execute_function(
                            function_name,
                            function_args,
                            claims_data
                        )
                        
                        print(f"[FUNCTION RESULT] {function_result}")
                        
                        # Add function result to context
                        self.context.add_function_result(function_name, function_result)
                        
                        # Add function result to messages for next iteration
                        messages.append({
                            "role": "assistant",
                            "content": assistant_message.content or "",
                            "tool_calls": [tc.model_dump() for tc in assistant_message.tool_calls]
                        })
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": function_name,
                            "content": function_result
                        })
                    
                    # Continue loop to let LLM process function results
                    continue
                
                else:
                    # LLM has made final decision
                    final_response = assistant_message.content
                    self.context.add_message("assistant", final_response)
                    
                    # Parse decision from response
                    decision = self._parse_decision(final_response)
                    decision['function_calls_made'] = iteration - 1
                    decision['mcp_context'] = self.context.get_context_summary()
                    
                    return decision
            
            except Exception as e:
                print(f"[ERROR] Function calling error: {e}")
                # Fallback to simple decision
                return {
                    'status': 'MANUAL_REVIEW',
                    'reason': f'Error during audit with function calling: {str(e)}',
                    'function_calls_made': iteration,
                    'error': True
                }
        
        # Max iterations reached
        return {
            'status': 'MANUAL_REVIEW',
            'reason': 'Audit process exceeded maximum function calls',
            'function_calls_made': max_iterations,
            'timeout': True
        }
    
    def _parse_decision(self, response: str) -> Dict[str, Any]:
        """Parse LLM decision from response text"""
        response_upper = response.upper()
        
        if 'APPROVED' in response_upper and 'REJECTED' not in response_upper:
            status = 'APPROVED'
        elif 'REJECTED' in response_upper:
            status = 'REJECTED'
        else:
            status = 'MANUAL_REVIEW'
        
        return {
            'status': status,
            'reason': response,
            'model_used': 'llama-3.3-70b with function calling'
        }
    
    def clear_context(self):
        """Clear conversation context for this session"""
        self.context.clear_history()
