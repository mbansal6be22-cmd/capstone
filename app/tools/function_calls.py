"""
Function calling tools for LLM
These functions can be called by the LLM to perform specific actions
"""
import sqlite3
from datetime import datetime
from typing import Dict, Any, List
import json

class ExpenseTools:
    """Tools that can be called by LLM via function calling"""
    
    @staticmethod
    def get_function_definitions() -> List[Dict[str, Any]]:
        """Return function definitions for LLM function calling"""
        return [
            {
                "type": "function",
                "function": {
                    "name": "get_employee_budget",
                    "description": "Get the current budget status for a specific employee and category",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "employee_name": {
                                "type": "string",
                                "description": "Name of the employee"
                            },
                            "category": {
                                "type": "string",
                                "enum": ["food", "travel", "hotel", "other"],
                                "description": "Expense category"
                            }
                        },
                        "required": ["employee_name", "category"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "check_policy_limit",
                    "description": "Check if an amount is within policy limits for a category",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "category": {
                                "type": "string",
                                "enum": ["food", "travel", "hotel", "other"],
                                "description": "Expense category"
                            },
                            "amount": {
                                "type": ["number", "string"],
                                "description": "Amount to check"
                            }
                        },
                        "required": ["category", "amount"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_employee_claim_history",
                    "description": "Get recent claim history for an employee",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "employee_name": {
                                "type": "string",
                                "description": "Name of the employee"
                            },
                            "limit": {
                                "type": ["integer", "string"],
                                "description": "Number of recent claims to retrieve (default: 5)"
                            }
                        },
                        "required": ["employee_name"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "calculate_total_spending",
                    "description": "Calculate total spending for an employee in a specific category",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "employee_name": {
                                "type": "string",
                                "description": "Name of the employee"
                            },
                            "category": {
                                "type": "string",
                                "enum": ["food", "travel", "hotel", "other", "all"],
                                "description": "Category to calculate, or 'all' for total"
                            }
                        },
                        "required": ["employee_name", "category"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "check_duplicate_claim",
                    "description": "Check if a similar claim already exists",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "employee_name": {
                                "type": "string",
                                "description": "Name of the employee"
                            },
                            "merchant": {
                                "type": "string",
                                "description": "Merchant name"
                            },
                            "amount": {
                                "type": ["number", "string"],
                                "description": "Claim amount"
                            }
                        },
                        "required": ["employee_name", "merchant", "amount"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_all_employees_spending",
                    "description": "Get spending summary for all employees across all categories or a specific category",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "category": {
                                "type": "string",
                                "enum": ["all", "food", "travel", "hotel", "other"],
                                "description": "Category to filter by, or 'all' for all categories (default: 'all')"
                            }
                        },
                        "required": []
                    }
                }
            }
        ]
    
    @staticmethod
    def execute_function(function_name: str, arguments: Dict[str, Any], claims_data: List[Dict]) -> str:
        """Execute the requested function and return result as JSON string"""
        
        # Type conversion helper to handle string inputs from LLM
        def safe_int(value, default=5):
            try:
                return int(value) if value is not None else default
            except (ValueError, TypeError):
                return default
        
        def safe_float(value, default=0.0):
            try:
                return float(value) if value is not None else default
            except (ValueError, TypeError):
                return default
        
        if function_name == "get_employee_budget":
            return ExpenseTools.get_employee_budget(
                arguments["employee_name"],
                arguments["category"],
                claims_data
            )
        
        elif function_name == "check_policy_limit":
            return ExpenseTools.check_policy_limit(
                arguments["category"],
                safe_float(arguments["amount"])
            )
        
        elif function_name == "get_employee_claim_history":
            return ExpenseTools.get_employee_claim_history(
                arguments["employee_name"],
                safe_int(arguments.get("limit", 5)),
                claims_data
            )
        
        elif function_name == "calculate_total_spending":
            return ExpenseTools.calculate_total_spending(
                arguments["employee_name"],
                arguments["category"],
                claims_data
            )
        
        elif function_name == "check_duplicate_claim":
            return ExpenseTools.check_duplicate_claim(
                arguments["employee_name"],
                arguments["merchant"],
                safe_float(arguments["amount"]),
                claims_data
            )
        
        elif function_name == "get_all_employees_spending":
            return ExpenseTools.get_all_employees_spending(
                arguments.get("category", "all"),
                claims_data
            )
        
        else:
            return json.dumps({"error": f"Unknown function: {function_name}"})
    
    @staticmethod
    def get_employee_budget(employee_name: str, category: str, claims_data: List[Dict]) -> str:
        """Get budget status for employee and category"""
        category_limits = {
            "food": 6000,
            "travel": 150000,
            "hotel": 10000,
            "other": 5000
        }
        
        limit = category_limits.get(category.lower(), 5000)
        
        # Calculate spending
        spent = sum(
            claim['amount'] for claim in claims_data
            if claim['name'] == employee_name 
            and claim.get('category', '').lower() == category.lower()
            and claim['status'] in ['APPROVED', 'PAID']
        )
        
        remaining = limit - spent
        percentage = (spent / limit * 100) if limit > 0 else 0
        
        result = {
            "employee": employee_name,
            "category": category,
            "limit": limit,
            "spent": spent,
            "remaining": remaining,
            "percentage_used": round(percentage, 1),
            "status": "within_budget" if remaining > 0 else "exceeded"
        }
        
        return json.dumps(result)
    
    @staticmethod
    def check_policy_limit(category: str, amount: float) -> str:
        """Check if amount is within policy limit"""
        category_limits = {
            "food": 6000,
            "travel": 150000,
            "hotel": 10000,
            "other": 5000
        }
        
        limit = category_limits.get(category.lower(), 5000)
        within_limit = amount <= limit
        
        result = {
            "category": category,
            "amount": amount,
            "limit": limit,
            "within_limit": within_limit,
            "excess": max(0, amount - limit)
        }
        
        return json.dumps(result)
    
    @staticmethod
    def get_employee_claim_history(employee_name: str, limit: int, claims_data: List[Dict]) -> str:
        """Get recent claims for employee"""
        employee_claims = [
            claim for claim in claims_data
            if claim['name'] == employee_name
        ]
        
        # Sort by date (most recent first) and limit
        recent_claims = sorted(
            employee_claims,
            key=lambda x: x.get('date', ''),
            reverse=True
        )[:limit]
        
        result = {
            "employee": employee_name,
            "total_claims": len(employee_claims),
            "recent_claims": recent_claims
        }
        
        return json.dumps(result)
    
    @staticmethod
    def calculate_total_spending(employee_name: str, category: str, claims_data: List[Dict]) -> str:
        """Calculate total spending"""
        if category.lower() == 'all':
            total = sum(
                claim['amount'] for claim in claims_data
                if claim['name'] == employee_name
                and claim['status'] in ['APPROVED', 'PAID']
            )
            result = {
                "employee": employee_name,
                "category": "all",
                "total_spent": total
            }
        else:
            total = sum(
                claim['amount'] for claim in claims_data
                if claim['name'] == employee_name
                and claim.get('category', '').lower() == category.lower()
                and claim['status'] in ['APPROVED', 'PAID']
            )
            result = {
                "employee": employee_name,
                "category": category,
                "total_spent": total
            }
        
        return json.dumps(result)
    
    @staticmethod
    def check_duplicate_claim(employee_name: str, merchant: str, amount: float, claims_data: List[Dict]) -> str:
        """Check for duplicate claims"""
        duplicates = [
            claim for claim in claims_data
            if claim['name'] == employee_name
            and claim.get('merchant', '').lower() == merchant.lower()
            and abs(claim['amount'] - amount) < 0.01
        ]
        
        result = {
            "employee": employee_name,
            "merchant": merchant,
            "amount": amount,
            "is_duplicate": len(duplicates) > 0,
            "duplicate_count": len(duplicates),
            "duplicate_claims": duplicates if duplicates else []
        }
        
        return json.dumps(result)
    
    @staticmethod
    def get_all_employees_spending(category: str = "all", claims_data: List[Dict] = None) -> str:
        """Get spending summary for all employees"""
        if not claims_data:
            return json.dumps({"error": "No claims data available"})
        
        # Filter approved/paid claims
        approved_claims = [c for c in claims_data if c.get('status') in ['APPROVED', 'PAID']]
        
        if not approved_claims:
            return json.dumps({
                "category": category,
                "total_employees": 0,
                "total_spending": 0,
                "employee_breakdown": [],
                "message": "No approved claims found"
            })
        
        # Group by employee
        employee_spending = {}
        category_totals = {}
        
        for claim in approved_claims:
            emp_name = claim.get('name', 'Unknown')
            claim_category = claim.get('category', 'other').lower()
            amount = claim.get('amount', 0)
            
            # Filter by category if specified
            if category != "all" and claim_category != category.lower():
                continue
            
            # Track employee spending
            if emp_name not in employee_spending:
                employee_spending[emp_name] = {
                    "food": 0,
                    "travel": 0,
                    "hotel": 0,
                    "other": 0,
                    "total": 0
                }
            
            employee_spending[emp_name][claim_category] = employee_spending[emp_name].get(claim_category, 0) + amount
            employee_spending[emp_name]["total"] += amount
            
            # Track category totals
            category_totals[claim_category] = category_totals.get(claim_category, 0) + amount
        
        # Build employee breakdown
        breakdown = []
        for emp_name, spending in employee_spending.items():
            breakdown.append({
                "employee": emp_name,
                "total_spent": spending["total"],
                "by_category": {
                    "food": spending["food"],
                    "travel": spending["travel"],
                    "hotel": spending["hotel"],
                    "other": spending["other"]
                }
            })
        
        # Sort by total spending (highest first)
        breakdown.sort(key=lambda x: x["total_spent"], reverse=True)
        
        result = {
            "category": category,
            "total_employees": len(employee_spending),
            "total_spending": sum(emp["total"] for emp in employee_spending.values()),
            "category_breakdown": category_totals,
            "employee_breakdown": breakdown,
            "top_spender": breakdown[0]["employee"] if breakdown else None
        }
        
        return json.dumps(result)
