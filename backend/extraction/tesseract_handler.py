import os
from typing import Optional

try:
    import pytesseract
    from PIL import Image, ImageEnhance, ImageFilter
    import pdf2image
    import numpy as np
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    print("WARNING: OCR dependencies not available. Install pytesseract, Pillow, and pdf2image for OCR support.")


def extract_text_from_image(image_path: str, lang: str = 'slk+eng') -> Optional[str]:
    """
    Extrahuje text z obrázka pomocou Tesseract OCR.

    Args:
        image_path: Cesta k obrázku
        lang: Jazyk pre OCR (default: slovenčina + angličtina)

    Returns:
        Extrahovaný text alebo None pri chybe
    """
    if not OCR_AVAILABLE:
        print("OCR is not available. Install pytesseract and Pillow.")
        return None

    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Obrázok nenájdený: {image_path}")

    try:
        image = Image.open(image_path)
        text = pytesseract.image_to_string(image, lang=lang)
        return text.strip() if text else None

    except Exception as e:
        print(f"Chyba pri OCR: {str(e)}")
        return None


def extract_text_from_scanned_pdf(pdf_path: str, lang: str = 'slk+eng') -> Optional[str]:
    """
    Extrahuje text zo skenovaného PDF pomocou OCR.
    Najprv konvertuje PDF na obrázky, potom aplikuje OCR.

    Args:
        pdf_path: Cesta k PDF súboru
        lang: Jazyk pre OCR (default: slovenčina + angličtina)

    Returns:
        Extrahovaný text alebo None pri chybe
    """
    if not OCR_AVAILABLE:
        print("OCR is not available. Install pytesseract, Pillow, and pdf2image.")
        return None

    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF súbor nenájdený: {pdf_path}")

    try:
        # Konvertuj PDF na obrázky
        images = pdf2image.convert_from_path(pdf_path, dpi=300)

        text = ""
        for i, image in enumerate(images):
            # Aplikuj OCR na každú stranu
            page_text = pytesseract.image_to_string(image, lang=lang)
            if page_text:
                text += page_text + "\n"

        return text.strip() if text else None

    except Exception as e:
        print(f"Chyba pri OCR skenovaného PDF: {str(e)}")
        return None


def is_supported_image_format(file_path: str) -> bool:
    """
    Zistí, či je súbor podporovaný formát obrázka.

    Args:
        file_path: Cesta k súboru

    Returns:
        True ak je podporovaný formát, False inak
    """
    supported_formats = ['.jpg', '.jpeg', '.png', '.tiff', '.tif', '.bmp']
    ext = os.path.splitext(file_path)[1].lower()
    return ext in supported_formats


def extract_identifiers_from_pdf(pdf_path: str, lang: str = 'slk+eng') -> dict:
    """
    Extrahuje identifikátory (IČO, DIČ, IČ DPH, názov) z celého PDF pre automatickú identifikáciu partnera.

    Args:
        pdf_path: Cesta k PDF súboru
        lang: Jazyk pre OCR (default: slovenčina + angličtina)

    Returns:
        Dictionary s extrahovanými identifikátormi:
        {
            'ico': '35950544' alebo None,
            'dic': '2022044431' alebo None,
            'ic_dph': 'SK2022044431' alebo None,
            'supplier_name': 'A & A Szabó s.r.o.' alebo None,
            'text': 'celý extrahovaný text'
        }
    """
    if not OCR_AVAILABLE:
        return {
            'ico': None,
            'dic': None,
            'ic_dph': None,
            'supplier_name': None,
            'text': None,
            'error': 'OCR is not available'
        }

    # Extrahuj celý text z PDF
    full_text = extract_text_from_scanned_pdf(pdf_path, lang=lang)

    if not full_text:
        return {
            'ico': None,
            'dic': None,
            'ic_dph': None,
            'supplier_name': None,
            'text': None,
            'error': 'Nepodarilo sa extrahovať text z PDF'
        }

    # Použij regex patterny na nájdenie identifikátorov
    from extraction.regex_patterns import extract_ico, extract_dic, extract_ic_dph, extract_supplier_name
    from extraction.parser import get_company_blacklist

    # Načítaj blacklist vlastnej firmy, aby sa preskočili naše identifikátory
    blacklist = get_company_blacklist()

    ico = extract_ico(full_text, blacklist=blacklist.get('ico', []))
    dic = extract_dic(full_text, blacklist=blacklist.get('dic', []))
    ic_dph = extract_ic_dph(full_text, blacklist=blacklist.get('ic_dph', []))
    supplier_name = extract_supplier_name(full_text)

    return {
        'ico': ico,
        'dic': dic,
        'ic_dph': ic_dph,
        'supplier_name': supplier_name,
        'text': full_text
    }


def extract_text_from_pdf_region(pdf_path: str, page_num: int, x: float, y: float, width: float, height: float, lang: str = 'slk+eng', field_name: str = None) -> Optional[dict]:
    """
    Extrahuje text z konkrétnej oblasti PDF pomocou OCR.

    Args:
        pdf_path: Cesta k PDF súboru
        page_num: Číslo strany (začína od 1)
        x: X súradnica ľavého horného rohu oblasti (v percentách, 0-100)
        y: Y súradnica ľavého horného rohu oblasti (v percentách, 0-100)
        width: Šírka oblasti (v percentách, 0-100)
        height: Výška oblasti (v percentách, 0-100)
        lang: Jazyk pre OCR (default: slovenčina + angličtina)
        field_name: Názov poľa (voliteľné) - používa sa pre optimalizáciu OCR nastavení

    Returns:
        Dictionary s extrahovaným textom a informáciami o oblasti, alebo None pri chybe
    """
    if not OCR_AVAILABLE:
        return {
            'status': 'error',
            'message': 'OCR is not available. Install pytesseract, Pillow, and pdf2image.',
            'text': None
        }

    if not os.path.exists(pdf_path):
        return {
            'status': 'error',
            'message': f'PDF súbor nenájdený: {pdf_path}',
            'text': None
        }

    try:
        # Konvertuj LEN požadovanú stranu PDF (OPTIMALIZÁCIA: rychlejšie ako konvertovať všetky strany)
        # Znížené DPI z 600 na 400 - stále dobrá kvalita, ale 2.25x rýchlejšie
        images = pdf2image.convert_from_path(
            pdf_path,
            dpi=400,
            first_page=page_num,
            last_page=page_num
        )

        if not images:
            return {
                'status': 'error',
                'message': f'Nepodarilo sa načítať stranu {page_num} z PDF.',
                'text': None
            }

        # Získaj obrázok (je len jeden, lebo sme konvertovali len jednu stranu)
        image = images[0]
        img_width, img_height = image.size

        # Prepočítaj percentá na pixely
        left = int((x / 100.0) * img_width)
        top = int((y / 100.0) * img_height)
        right = int(((x + width) / 100.0) * img_width)
        bottom = int(((y + height) / 100.0) * img_height)

        # Orezaj obrázok na požadovanú oblasť
        cropped_image = image.crop((left, top, right, bottom))

        # === PREPROCESSING PRE LEPŠIU KVALITU OCR ===

        # Detekcia typu poľa - numerické polia potrebujú iné nastavenie
        # Len polia ktoré obsahujú VÝHRADNE číselné hodnoty (sumy, DPH základy/sumy)
        is_numeric_field = field_name and (
            field_name.startswith('dph_') or
            field_name in ['suma_bez_dph', 'suma_s_dph', 'suma_dph_total', 'variabilny_symbol']
        )

        # 1. Konvertuj na grayscale
        cropped_image = cropped_image.convert('L')

        # 2. Pre numerické polia použij miernejší kontrast
        if is_numeric_field:
            enhancer = ImageEnhance.Contrast(cropped_image)
            cropped_image = enhancer.enhance(1.5)  # Miernejší kontrast pre čísla
        else:
            enhancer = ImageEnhance.Contrast(cropped_image)
            cropped_image = enhancer.enhance(2.0)  # Silnejší kontrast pre text

        # 3. Aplikuj threshold podľa typu poľa (VYPNUTÉ zaostrenie pre rýchlosť)
        if not is_numeric_field:
            # Konvertuj na binárny obrázok (čierna/biela) pre text
            img_array = np.array(cropped_image)
            threshold = 128
            img_array = np.where(img_array > threshold, 255, 0).astype(np.uint8)
            cropped_image = Image.fromarray(img_array)
        else:
            # Pre numerické polia použij veľmi nízky threshold aby sa nezstratili tenké znaky (čiarky, bodky)
            img_array = np.array(cropped_image)
            threshold = 80  # Znížené z 100 na 80 - zachová tenké znaky ako čiarky
            img_array = np.where(img_array > threshold, 255, 0).astype(np.uint8)
            cropped_image = Image.fromarray(img_array)

            # Dodatočne aplikuj dilate na zhrubnutie tenkých čiar (čiarky, bodky)
            # Toto pomôže OCR lepšie rozpoznať interpunkciu
            try:
                from scipy import ndimage
                cropped_image_array = np.array(cropped_image)
                # Dilate len pre čierne pixely (znaky)
                dilated = ndimage.binary_dilation(cropped_image_array < 128, iterations=1)
                cropped_image_array = np.where(dilated, 0, 255).astype(np.uint8)
                cropped_image = Image.fromarray(cropped_image_array)
            except ImportError:
                # Scipy nie je nainštalované - pokračuj bez dilation
                pass

        # DEBUG: Ulož spracovaný obrázok pre analýzu (voliteľné)
        # Pomôže diagnostikovať problémy s OCR
        debug_mode = os.environ.get('OCR_DEBUG', 'false').lower() == 'true'
        if debug_mode:
            debug_dir = '/tmp/ocr_debug'
            os.makedirs(debug_dir, exist_ok=True)
            debug_filename = f"{debug_dir}/{field_name or 'unknown'}_{page_num}.png"
            cropped_image.save(debug_filename)
            print(f"[OCR DEBUG] Saved processed image to: {debug_filename}")

        # Aplikuj OCR na orezanú a spracovanú oblasť s konfiguráciou podľa typu poľa
        if is_numeric_field:
            # Pre numerické polia:
            # PSM 7 = jeden riadok textu (optimálne pre čísla)
            # tessedit_char_whitelist = povolené znaky (číslice, medzera, čiarka, bodka, €)
            # POZOR: Whitelist musí byť BEZ úvodzoviek!
            custom_config = r'--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789., '
        else:
            # Pre textové polia:
            # PSM 6 = jeden blok textu
            custom_config = r'--oem 3 --psm 6'

        text = pytesseract.image_to_string(cropped_image, lang=lang, config=custom_config)

        # DEBUG: Vypíš raw OCR výstup
        if debug_mode or field_name:
            print(f"[OCR] Field: {field_name}, Page: {page_num}, Raw text: '{text}', Config: {custom_config}")

        # Vyčisti text - odstráň bežné prefixy ak ich používateľ označil
        cleaned_text = text.strip() if text else ''

        # Odstráň bežné labely ktoré môžu byť v označenej oblasti
        prefixes_to_remove = [
            r'IČO:?\s*', r'lČO:?\s*', r'ICO:?\s*', r'1CO:?\s*',  # IČO
            r'DIČ:?\s*', r'DIC:?\s*', r'DlČ:?\s*',  # DIČ
            r'IČ\s*DPH:?\s*', r'IC\s*DPH:?\s*',  # IČ DPH
            r'Číslo faktúry:?\s*', r'Cislo faktury:?\s*', r'Invoice:?\s*',  # Číslo faktúry
            r'IBAN:?\s*', r'Číslo účtu:?\s*',  # IBAN
            r'Suma:?\s*', r'Celkom:?\s*',  # Sumy
        ]

        import re
        for prefix in prefixes_to_remove:
            cleaned_text = re.sub(prefix, '', cleaned_text, flags=re.IGNORECASE)

        cleaned_text = cleaned_text.strip()

        return {
            'status': 'success',
            'text': cleaned_text,
            'region': {
                'page': page_num,
                'x': x,
                'y': y,
                'width': width,
                'height': height
            }
        }

    except Exception as e:
        return {
            'status': 'error',
            'message': f'Chyba pri OCR oblasti: {str(e)}',
            'text': None
        }
