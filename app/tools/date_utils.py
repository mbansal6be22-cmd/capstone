import re
from typing import List, Optional
from datetime import datetime
import logging
from dateutil import parser as dateparser


def extract_dates(text: str) -> List[str]:
    """
    Extract all possible date strings from OCR invoice text using regex.
    """
    patterns = [
        r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b',
        r'\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b',
        r'\b\d{1,2}[.]\d{1,2}[.]\d{2,4}\b',
        r'\b\d{1,2}(st|nd|rd|th)?\s+[A-Za-z]{3,9}[,]?\s+\d{2,4}\b',
        r'\b[A-Za-z]{3,9}\s+\d{1,2}(st|nd|rd|th)?[,]?\s+\d{2,4}\b',
        r'\b\d{1,2}-[A-Za-z]{3,9}-\d{2,4}\b',
        r'\b\d{8}\b',
        r'(?:date|dated|inv\s*date|invoice\s*date)[\s:,-]*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',
        r'(?:date|dated|inv\s*date|invoice\s*date)[\s:,-]*[A-Za-z]{3,9}\s+\d{1,2}[,]?\s+\d{2,4}',
    ]

    combined = '|'.join(f'({p})' for p in patterns)
    matches = re.findall(combined, text, flags=re.IGNORECASE)

    results = []
    for tup in matches:
        for m in tup:
            if m and m.strip():
                results.append(m.strip())

    logging.debug(f"[utils] Date candidates: {results}")
    return results


def normalize_date(date_str: str) -> Optional[str]:
    """
    Normalize date to YYYY-MM-DD
    """
    if not date_str:
        return None

    s = date_str.strip()
    s = re.sub(r'(\d{1,2})(st|nd|rd|th)', r'\1', s, flags=re.IGNORECASE)
    s = re.sub(r'^(date|dated|inv\s*date|invoice\s*date)[\s:,-]*', '', s, flags=re.IGNORECASE)
    s = s.replace(',', '')

    try:
        dt = dateparser.parse(s, dayfirst=True)
        if dt:
            return dt.strftime("%Y-%m-%d")
    except:
        pass

    logging.warning(f"[utils] Could not normalize date: {date_str}")
    return None