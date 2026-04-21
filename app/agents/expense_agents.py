"""
Multi-Agent System for Expense Claim Validation.
Two main agents: Parser Agent and Auditor Agent.
"""

import os
from typing import Dict, Tuple
from dotenv import load_dotenv

from app.tools.vision_parser import parse_receipt
from app.prompts.extraction_prompt import process_extraction_simple
from app.agents.validation_layer import ReceiptValidator, ValidationError
import uuid
import logging
from app.rag.policy_rag import PolicyRAG
from app.db.database import check_budget, get_or_create_employee

load_dotenv()


class ParserAgent:
    """
    Parser Agent - Extracts and normalizes receipt data.
    
    Responsibilities:
    1. Parse receipt image using GPT-4 Vision
    2. Normalize and validate extracted data using LangChain prompts
    3. Return structured JSON
    """
    
    def __init__(self):
        """Initialize Parser Agent."""
        self.name = "Parser Agent"
    
    def process_receipt(self, image_path: str) -> Dict:
        """
        Process receipt image and return structured data.
        
        Args:
            image_path: Path to receipt image file
        
        Returns:
            Dictionary with: merchant, amount, date, category, confidence, status
        
        Raises:
            ValueError: If parsing fails
        """
        print(f"🤖 {self.name}: Processing receipt image...")
        
        try:
            # Step 1: Extract data using vision parser (now includes preprocessing + EasyOCR)
            raw_data = parse_receipt(image_path)
            
            # Check if manual review is required due to poor OCR
            if raw_data.get('status') == 'manual_review_required':
                print(f"⚠ {self.name}: OCR quality insufficient - flagging for manual review")
                return {
                    'merchant': raw_data.get('merchant', 'unknown'),
                    'amount': raw_data.get('amount', 0.0),
                    'date': raw_data.get('date', 'unknown'),
                    'category': raw_data.get('category', 'other'),
                    'confidence': raw_data.get('confidence', 0.0),
                    'status': 'manual_review_required',
                    'ocr_text': raw_data.get('ocr_text', '')
                }
            
            # Step 2: Use the data directly from vision parser (already validated by Groq)
            # No need for additional normalization - vision parser already extracted clean data
            normalized_data = {
                'merchant': raw_data.get('merchant') or 'Unknown Merchant',
                'amount': raw_data.get('amount', 0.0),
                'date': raw_data.get('date') or 'Date Not Found',
                'category': raw_data.get('category', 'other')
            }
            
            # Add confidence and status from OCR
            normalized_data['confidence'] = raw_data.get('confidence', 0.5)
            normalized_data['status'] = raw_data.get('status', 'success')
            
            print(f"✓ {self.name}: Extracted {normalized_data['category']} expense of ${normalized_data['amount']} (confidence: {normalized_data.get('confidence', 0):.2f})")
            
            return normalized_data
            
        except Exception as e:
            print(f"✗ {self.name}: Failed to process receipt - {str(e)}")
            raise ValueError(f"Parser Agent error: {str(e)}")
    
    def process_receipt_bytes(self, image_bytes: bytes) -> Dict:
        """
        Process receipt from bytes (for API uploads).
        
        Args:
            image_bytes: Raw image bytes
        
        Returns:
            Dictionary with: merchant, amount, date, category
        """
        import tempfile
        import os
        
        print(f"🤖 {self.name}: Processing receipt from uploaded image...")
        
        # Save bytes to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp_file:
            tmp_file.write(image_bytes)
            tmp_path = tmp_file.name
        
        try:
            result = self.process_receipt(tmp_path)
            return result
        finally:
            # Clean up temporary file
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


class AuditorAgent:
    """
    Auditor Agent - Validates expenses against policy and budget.
    
    Responsibilities:
    1. Check policy compliance using RAG system
    2. Check budget constraints using SQL database
    3. Make final approval decision
    4. Provide detailed reasoning
    """
    
    def __init__(self, policy_rag: PolicyRAG):
        """
        Initialize Auditor Agent.
        
        Args:
            policy_rag: PolicyRAG instance for policy checking
        """
        self.name = "Auditor Agent"
        self.policy_rag = policy_rag
    
    def audit_expense(
        self,
        receipt_data: Dict,
        employee_name: str
    ) -> Tuple[str, str, Dict]:
        """
        Audit expense claim against policy and budget.
        
        Args:
            receipt_data: Structured receipt data (merchant, amount, date, category, confidence, status)
            employee_name: Name of employee making the claim
        
        Returns:
            Tuple of (decision, reason, details) where:
            - decision: "APPROVED" or "FLAGGED" or "MANUAL_REVIEW"
            - reason: Detailed explanation
            - details: Dict with policy_check, budget_check, and breakdown
        """
        print(f"🤖 {self.name}: Auditing expense for {employee_name}...")
        
        amount = receipt_data.get('amount', 0)
        category = receipt_data.get('category', 'other')
        merchant = receipt_data.get('merchant', 'Unknown')
        confidence = receipt_data.get('confidence', 0.0)
        ocr_status = receipt_data.get('status', 'success')
        
        # Check if manual review is required due to poor OCR
        if ocr_status == 'manual_review_required':
            print(f"⚠ {self.name}: Manual review required - OCR confidence too low")
            return (
                "MANUAL_REVIEW",
                f"Manual review required: OCR extraction had low confidence ({confidence:.2f}). Please verify receipt details manually.",
                {
                    "policy_check": {"status": "skipped", "reason": "Manual review required"},
                    "budget_check": {"within_budget": True, "message": "Not checked - manual review needed"},
                    "expense_details": {
                        "merchant": merchant,
                        "amount": amount,
                        "category": category,
                        "date": receipt_data.get('date', ''),
                        "confidence": confidence,
                        "ocr_status": ocr_status
                    }
                }
            )
        
        # Step 1: Check policy compliance using RAG
        print(f"   📋 Checking policy compliance...")
        policy_status, policy_reason = self.policy_rag.check_policy_violation(receipt_data)
        
        # Step 2: Check budget constraints using SQL
        print(f"   💰 Checking budget limits...")
        
        # Ensure employee exists in database
        employee_id = get_or_create_employee(employee_name)
        budget_check = check_budget(employee_name, amount)
        
        # Step 3: Make final decision
        decision = "APPROVED"
        reasons = []
        
        # Add confidence warning if low but not requiring manual review
        if confidence < 0.6:
            reasons.append(f"Low OCR Confidence ({confidence:.2f}) - verify details")
        
        # Check policy violation
        if policy_status == "not_allowed":
            decision = "FLAGGED"
            reasons.append(f"Policy Violation: {policy_reason}")
        else:
            reasons.append(f"Policy OK: {policy_reason}")
        
        # Check budget violation
        if not budget_check['within_budget']:
            decision = "FLAGGED"
            reasons.append(f"Budget Exceeded: {budget_check['message']}")
        else:
            reasons.append(f"Budget OK: {budget_check['message']}")
        
        # Compile final reason
        final_reason = " | ".join(reasons)
        
        # Create detailed breakdown
        details = {
            "policy_check": {
                "status": policy_status,
                "reason": policy_reason
            },
            "budget_check": {
                "within_budget": budget_check['within_budget'],
                "monthly_budget": budget_check['monthly_budget'],
                "current_spent": budget_check['current_spent'],
                "remaining": budget_check['remaining'],
                "new_total": budget_check['new_total'],
                "message": budget_check['message']
            },
            "expense_details": {
                "merchant": merchant,
                "amount": amount,
                "category": category,
                "date": receipt_data.get('date', ''),
                "confidence": confidence,
                "ocr_status": ocr_status
            }
        }
        
        print(f"✓ {self.name}: Decision = {decision}")
        
        return decision, final_reason, details


class ExpenseValidationSystem:
    """
    Complete multi-agent expense validation system.
    Coordinates Parser Agent and Auditor Agent.
    """
    
    def __init__(self, policy_file: str = "policy.txt"):
        """
        Initialize the expense validation system.
        
        Args:
            policy_file: Path to policy document
        """
        print("🚀 Initializing Expense Validation System...")
        
        # Initialize RAG system
        self.policy_rag = PolicyRAG(policy_file, use_pdf=False)

        # Initialize agents
        self.parser_agent = ParserAgent()
        self.auditor_agent = AuditorAgent(self.policy_rag)

        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s %(levelname)s %(message)s',
            handlers=[logging.StreamHandler()]
        )
        print("✓ System ready: Parser Agent + Auditor Agent + Validation Layer")
    
    def validate_expense_claim(
        self,
        image_path: str,
        employee_name: str
    ) -> Dict:
        """
        Complete expense validation workflow with strict validation layer and observability.
        """
        request_id = str(uuid.uuid4())
        logging.info(f"[request_id={request_id}] EXPENSE VALIDATION - {employee_name}")
        try:
            # Step 1: Parser Agent extracts receipt data
            receipt_data = self.parser_agent.process_receipt(image_path)
            logging.info(f"[request_id={request_id}] Raw OCR: {receipt_data.get('ocr_text', '')[:200]}")
            # Step 2: Validation Layer
            try:
                validated_data = ReceiptValidator.validate(receipt_data)
                logging.info(f"[request_id={request_id}] Validation passed.")
            except ValidationError as ve:
                logging.warning(f"[request_id={request_id}] Validation failed: {ve}")
                # Mark as manual review required, do not proceed to Auditor
                return {
                    "success": False,
                    "employee_name": employee_name,
                    "receipt_data": receipt_data,
                    "decision": "MANUAL_REVIEW",
                    "reason": f"Validation failed: {ve}",
                    "details": {"validation_errors": receipt_data.get("validation_errors", [])},
                    "request_id": request_id
                }
            # Step 3: Auditor Agent validates expense
            decision, reason, details = self.auditor_agent.audit_expense(
                validated_data,
                employee_name
            )
            # Step 4: Compile final result
            result = {
                "success": True,
                "employee_name": employee_name,
                "receipt_data": validated_data,
                "decision": decision,
                "reason": reason,
                "details": details,
                "request_id": request_id
            }
            logging.info(f"[request_id={request_id}] FINAL DECISION: {decision}")
            return result
        except Exception as e:
            logging.error(f"[request_id={request_id}] Validation failed: {str(e)}")
            return {
                "success": False,
                "employee_name": employee_name,
                "error": str(e),
                "decision": "ERROR",
                "reason": f"System error: {str(e)}",
                "request_id": request_id
            }
    
    def validate_expense_claim_bytes(
        self,
        image_bytes: bytes,
        employee_name: str
    ) -> Dict:
        """
        Validate expense from uploaded image bytes (for API use) with strict validation and observability.
        """
        import tempfile
        import os
        request_id = str(uuid.uuid4())
        logging.info(f"[request_id={request_id}] EXPENSE VALIDATION - {employee_name}")
        # Save bytes to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp_file:
            tmp_file.write(image_bytes)
            tmp_path = tmp_file.name
        try:
            receipt_data = self.parser_agent.process_receipt(tmp_path)
            logging.info(f"[request_id={request_id}] Raw OCR: {receipt_data.get('ocr_text', '')[:200]}")
            try:
                validated_data = ReceiptValidator.validate(receipt_data)
                logging.info(f"[request_id={request_id}] Validation passed.")
            except ValidationError as ve:
                logging.warning(f"[request_id={request_id}] Validation failed: {ve}")
                return {
                    "success": False,
                    "employee_name": employee_name,
                    "receipt_data": receipt_data,
                    "decision": "MANUAL_REVIEW",
                    "reason": f"Validation failed: {ve}",
                    "details": {"validation_errors": receipt_data.get("validation_errors", [])},
                    "request_id": request_id
                }
            decision, reason, details = self.auditor_agent.audit_expense(
                validated_data,
                employee_name
            )
            result = {
                "success": True,
                "employee_name": employee_name,
                "receipt_data": validated_data,
                "decision": decision,
                "reason": reason,
                "details": details,
                "request_id": request_id
            }
            logging.info(f"[request_id={request_id}] FINAL DECISION: {decision}")
            return result
        except Exception as e:
            logging.error(f"[request_id={request_id}] Validation failed: {str(e)}")
            return {
                "success": False,
                "employee_name": employee_name,
                "error": str(e),
                "decision": "ERROR",
                "reason": f"System error: {str(e)}",
                "request_id": request_id
            }
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


# Example usage
if __name__ == "__main__":
    # Initialize system
    system = ExpenseValidationSystem()
    
    # Validate an expense claim
    result = system.validate_expense_claim(
        image_path="sample_receipt.jpg",
        employee_name="John Doe"
    )
    
    print(f"\nResult: {result['decision']}")
    print(f"Reason: {result['reason']}")
