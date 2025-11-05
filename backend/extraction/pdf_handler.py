import os
from typing import Optional

try:
    import pdfplumber
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("WARNING: pdfplumber not available. Install pdfplumber, Pillow, and pypdfium2 for PDF support.")


def extract_text_from_pdf(pdf_path: str) -> Optional[str]:
    """
    Extrahuje text z PDF súboru pomocou pdfplumber.

    Args:
        pdf_path: Cesta k PDF súboru

    Returns:
        Extrahovaný text alebo None pri chybe
    """
    if not PDF_AVAILABLE:
        print("PDF extraction not available. Install pdfplumber.")
        return None

    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF súbor nenájdený: {pdf_path}")

    try:
        text = ""
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

        return text.strip() if text else None

    except Exception as e:
        print(f"Chyba pri extrahovaní textu z PDF: {str(e)}")
        return None


def get_pdf_info(pdf_path: str) -> dict:
    """
    Získa informácie o PDF súbore.

    Args:
        pdf_path: Cesta k PDF súboru

    Returns:
        Dictionary s informáciami o PDF (počet strán, metadata, atď.)
    """
    if not PDF_AVAILABLE:
        return {'pages': 0, 'metadata': {}, 'has_text': False}

    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF súbor nenájdený: {pdf_path}")

    try:
        with pdfplumber.open(pdf_path) as pdf:
            return {
                'pages': len(pdf.pages),
                'metadata': pdf.metadata,
                'has_text': bool(pdf.pages[0].extract_text()) if pdf.pages else False
            }
    except Exception as e:
        print(f"Chyba pri čítaní PDF info: {str(e)}")
        return {'pages': 0, 'metadata': {}, 'has_text': False}


def is_text_pdf(pdf_path: str) -> bool:
    """
    Zistí, či PDF obsahuje text (nie je len sken).

    Args:
        pdf_path: Cesta k PDF súboru

    Returns:
        True ak PDF obsahuje text, False inak
    """
    info = get_pdf_info(pdf_path)
    return info.get('has_text', False)
