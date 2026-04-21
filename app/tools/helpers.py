from .date_utils import extract_dates, normalize_date


def process_date(text: str):
    """
    Extract and normalize date safely
    """
    candidates = extract_dates(text)

    for c in candidates:
        norm = normalize_date(c)
        if norm:
            return norm

    return None


# Existing functions (keep them)
def validate_image_format(filename: str) -> bool:
    valid_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp']
    return any(filename.lower().endswith(ext) for ext in valid_extensions)


def format_currency(amount: float) -> str:
    return f"${amount:,.2f}"