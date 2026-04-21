"""
Validation Layer for Expense Claim System
Strictly validates structured OCR data before passing to Auditor Agent.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime

class ValidationError(Exception):
    pass

class ReceiptValidator:
    """
    Validates structured receipt data from Parser Agent.
    Rejects fake defaults and low-confidence/unverified fields.
    """
    CRITICAL_FIELDS = ["merchant", "amount", "date"]
    
    @staticmethod
    def _normalize_date(date_str: str) -> str:
        """
        Try to parse a date string in various common formats and return YYYY-MM-DD, or raise ValueError if not possible.
        """
        import re
        from dateutil import parser as dateparser
        if not date_str or str(date_str).strip().lower() in ["1900-01-01", "none", "null", "unknown", ""]:
            raise ValueError("No valid date string")
        s = str(date_str).strip()
        # Try to extract a date substring if extra text is present
        # e.g. "Date: 04/15/2026" or "Invoice Date: 2026-04-15"
        date_match = re.search(r'(\d{4}-\d{2}-\d{2})', s)
        if date_match:
            return date_match.group(1)
        date_match = re.search(r'(\d{2}/\d{2}/\d{4})', s)
        if date_match:
            # Try MM/DD/YYYY and DD/MM/YYYY
            try:
                dt = datetime.strptime(date_match.group(1), "%m/%d/%Y")
                return dt.strftime("%Y-%m-%d")
            except Exception:
                try:
                    dt = datetime.strptime(date_match.group(1), "%d/%m/%Y")
                    return dt.strftime("%Y-%m-%d")
                except Exception:
                    pass
        # Try dateutil parser (handles many formats)
        try:
            dt = dateparser.parse(s, dayfirst=False, yearfirst=False)
            if dt:
                return dt.strftime("%Y-%m-%d")
        except Exception:
            pass
        # Try with dayfirst=True
        try:
            dt = dateparser.parse(s, dayfirst=True, yearfirst=False)
            if dt:
                return dt.strftime("%Y-%m-%d")
        except Exception:
            pass
        raise ValueError("Could not parse date")

    @staticmethod
    def validate(receipt_data: Dict[str, Any]) -> Dict[str, Any]:
        errors: List[str] = []
        validated = dict(receipt_data)

        # Merchant: must not be None, empty, or 'Unknown'
        merchant = validated.get("merchant")
        if not merchant or str(merchant).strip().lower() in ["unknown", "none", "null", ""]:
            errors.append("Invalid or missing merchant")
            validated["merchant"] = None

        # Amount: must be > 0
        amount = validated.get("amount")
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            amount = 0.0
        if amount <= 0:
            errors.append("Invalid or missing amount")
            validated["amount"] = None
        else:
            validated["amount"] = round(amount, 2)

        # Date: robust normalization and validation
        date = validated.get("date")
        import logging
        if not date or str(date).strip().lower() in ["1900-01-01", "none", "null", "unknown", ""]:
            logging.warning("[validation] Date missing or unparseable, will FLAG and request manual review.")
            validated["date"] = None
            validated["status"] = "FLAGGED"
            validated["validation_errors"] = ["Date missing or unparseable"]
            validated["requires_manual_review"] = True
            return validated
        else:
            # Try to normalize to YYYY-MM-DD
            try:
                normalized = ReceiptValidator._normalize_date(date)
                validated["date"] = normalized
            except Exception:
                logging.warning("[validation] Date not in YYYY-MM-DD format or unparseable, will FLAG and request manual review.")
                validated["date"] = None
                validated["status"] = "FLAGGED"
                validated["validation_errors"] = ["Date missing or unparseable"]
                validated["requires_manual_review"] = True
                return validated

        # Confidence: must be present (FIX #7: Weak OCR → manual review, not reject)
        confidence = validated.get("confidence", 0.0)
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0
        validated["confidence"] = confidence
        
        # If confidence is low, flag for manual review instead of rejecting
        if confidence < 0.4:
            errors.append(f"Low confidence ({confidence:.2f}) - requires manual review")

        # Status: set to manual_review_required if any critical error (FIX #7: Don't reject weak OCR)
        if errors:
            validated["status"] = "manual_review_required"
            validated["validation_errors"] = errors
            validated["requires_manual_review"] = True
            # Don't raise exception - return for manual review instead
            return validated
        else:
            validated["status"] = "success"
            validated["validation_errors"] = []
        return validated
