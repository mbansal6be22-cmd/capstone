"""
Parser Agent - Extracts receipt data from images.
Uses vision_parser module with pytesseract OCR and Groq LLM.
"""

import os
from typing import Dict
from dotenv import load_dotenv

load_dotenv()


class ParserAgent:
    """
    Agent responsible for parsing receipt images.
    Delegates to vision_parser for actual extraction.
    """
    
    def __init__(self):
        """
        Initialize Parser Agent.
        """
        pass
    
    def parse_receipt(self, image_bytes: bytes) -> Dict:
        """
        Extract structured data from receipt image.
        
        Args:
            image_bytes: Raw image bytes
        
        Returns:
            Dictionary with keys: amount, date, category
        """
        # Step 1: Use image directly - OCR is handled by vision_parser
        # This agent just uses the vision parser's parse_receipt function
        from app.tools.vision_parser import parse_receipt as vision_parse
        
        # Create temporary file for vision parser
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp:
            tmp.write(image_bytes)
            tmp_path = tmp.name
        
        try:
            result = vision_parse(tmp_path)
            return result
        finally:
            import os
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    
    def _parse_response(self, content: str) -> Dict:
        """
        Parse GPT response into structured data.
        
        Args:
            content: Raw GPT response text
        
        Returns:
            Dictionary with parsed fields
        """
        parsed_data = {}
        
        for line in content.split('\n'):
            if 'Amount:' in line:
                try:
                    # Extract numeric value, remove all currency symbols and commas (INR only)
                    amount_str = line.split('Amount:')[1].strip()
                    for symbol in ['$', ',', 'USD', 'usd', 'INR', '₹']:
                        amount_str = amount_str.replace(symbol, '')
                    parsed_data['amount'] = float(amount_str)
                except:
                    parsed_data['amount'] = 0.0
            elif 'Date:' in line:
                parsed_data['date'] = line.split('Date:')[1].strip()
            elif 'Category:' in line:
                # Standardize category to INR policy
                cat = line.split('Category:')[1].strip().lower()
                if cat == 'meal':
                    cat = 'food'
                elif cat == 'transportation':
                    cat = 'travel'
                parsed_data['category'] = cat
        return parsed_data
