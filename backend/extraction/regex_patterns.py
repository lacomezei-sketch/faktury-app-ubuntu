import re

# IČO (8-10 číslic, bez pomlčiek alebo s ними)
# Toleruje OCR chyby: ICO, 1CO, lCO, lco, Ico, atď.
# Toleruje medzeru pred dvojbodkou: "ICO :" aj "ICO:"
ICO_PATTERN = r'(?:[IlL1i][CcČč][OoO0])\s*:?\s*([0-9]{8,10})'

# DIČ (9-10 znakov, bez medzier)
# Toleruje OCR chyby: DIC, D1C, Dtc, dlc, atď.
# Toleruje medzeru pred dvojbodkou: "DIC :" aj "DIC:"
DIC_PATTERN = r'(?:[DdDl][IiLl1][CcČč])\s*:?\s*([0-9]{9,10})'

# IČ DPH (SK + 10 číslic)
# Toleruje OCR chyby: ICDPH, IC DPH, IČ DPH, lc DPH, atď.
# Toleruje medzeru pred dvojbodkou: "IC DPH :" aj "IC DPH:"
IC_DPH_PATTERN = r'(?:[IiLl1][CcČč][\s-]*[DdDl][PpPl][HhHl])\s*:?\s*([Ss][Kk][0-9O]{10})'

# IBAN (slovenský formát: SK + 22 čísel)
# Podporuje "IBAN:", "Číslo účtu:", alebo len samostatné SK číslo
IBAN_PATTERN = r'(?:IBAN|Č[ií]slo účtu|Cislo uctu):?\s*([A-Z]{2}[0-9]{2}[A-Z0-9]{10,30})'

# Faktúra číslo - rôzne varianty
INVOICE_PATTERNS = [
    r'FAKTÚRA\s*č\.?:?\s*([A-Z0-9\-/]+)',
    r'FAKTUR[AÚ]\s*[:\s]+([0-9]{8,10})',  # HKK MOTO format: "FAKTURA\n20250183"
    r'FAKTUR[AÚ]\s*\n[^\n]+:\s*([0-9]{8,10})',  # HKK MOTO: "FAKTURA\naddress : 20250183"
    r'INVOICE\s*(?:NO|NUMBER)?\.?:?\s*([A-Z0-9\-/]+)',
    r'FAKTURA\s*č\.?:?\s*([A-Z0-9\-/]+)',
    r'(?:FA|FV)\s*č\.?\s*([A-Z0-9\-/]+)',
    r'Faktúra\s*-\s*daňový doklad\s*-\s*([0-9]+)',  # Alza.sk format
    r'Daňový doklad:\s*Faktúra\s+([A-Z0-9\-/]+)',   # Alternative format
    r'Faktúra\s+(?:číslo|number)?\s*[:.]?\s*([A-Z0-9\-/]+)',  # More flexible
    r'(?:[CcČč][IiLl1][SsŠš][RrLl][OoO0]):?\s*([A-Z0-9O]{8,12})',  # OCR: "Cisro:", "Clslo:", atď. + toleruje O namiesto 0
]

# Variabilný symbol
VARIABILNY_SYMBOL_PATTERN = r'(?:Variabilný symbol|VS|Var\.?\s*Symbol|Variabilny symbol):?\s*([0-9]{1,10})'

# Konštantný symbol
KONSTANTNY_SYMBOL_PATTERN = r'(?:Konštantný symbol|KS|Const\.?\s*Symbol):?\s*([0-9]{10})'

# Dátumy (SK formát: DD.MM.YYYY alebo D.M.YYYY)
DATE_PATTERN = r'(\d{1,2})\.(\d{1,2})\.(\d{4})'

# Anglický formát dátumov: "October 26, 2025" alebo "Oct 26, 2025"
DATE_PATTERN_EN = r'(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+(\d{1,2}),?\s+(\d{4})'

# Dátum vyhotovenia
DATUM_VYHOTOVENIA_PATTERNS = [
    r'(?:Dátum vyhotovenia|Dátum vystavenia|Vystavené|Issued|Date):?\s*' + DATE_PATTERN,
    r'(?:Datum vystaveni|Datum vyhotoveni):?\s*' + DATE_PATTERN,
    r'(?:Deň vyhotovenia):?\s*' + DATE_PATTERN,  # HKK MOTO format
    r'(?:Date of issue):?\s+' + DATE_PATTERN_EN,  # Anglický formát
]

# Dátum splatnosti
DATUM_SPLATNOSTI_PATTERNS = [
    r'(?:Dátum splatnosti|Splatnosť|Due date|Due):?\s*' + DATE_PATTERN,
    r'(?:Datum splatnosti):?\s*' + DATE_PATTERN,
    r'(?:Deň splatnosti):?\s*' + DATE_PATTERN,  # HKK MOTO format
    r'(?:Date due):?\s+' + DATE_PATTERN_EN,  # Anglický formát
]

# Dátum dodania
DATUM_DODANIA_PATTERNS = [
    r'(?:Dátum dodania|Dátum dodávky|Dodané|Delivered|Delivery date):?\s*' + DATE_PATTERN,
    r'(?:Datum dodani|DUZP):?\s*' + DATE_PATTERN,
    r'(?:Dodanie tovaru/služby):?\s*' + DATE_PATTERN,  # HKK MOTO format
    r'(?:Delivery date):?\s+' + DATE_PATTERN_EN,  # Anglický formát
]

# Sumy (s € alebo bez, s medzerou alebo bez)
# Podpora formátov: 123,45 €, 123.45, 1 234,56 €, 1234.56
AMOUNT_PATTERN = r'([0-9]{1,3}(?:[\s\u00a0]?[0-9]{3})*[,\.][0-9]{2})\s*€?'

# Suma bez DPH
SUMA_BEZ_DPH_PATTERNS = [
    r'(?:Celkom bez DPH|Základ DPH|Spolu bez DPH|Subtotal):?\s*' + AMOUNT_PATTERN,
    r'(?:Celkem bez DPH|Zaklad dane):?\s*' + AMOUNT_PATTERN,
]

# Suma s DPH
SUMA_S_DPH_PATTERNS = [
    r'(?:Celkom s DPH|Spolu s DPH|K úhrade|Total|Amount due):?\s*' + AMOUNT_PATTERN,
    r'(?:Celkem s DPH|K uhrade):?\s*' + AMOUNT_PATTERN,
    r'Celkom:\s*' + AMOUNT_PATTERN + r'\s*EUR',  # Alza format
    r'Celková suma:\s*' + AMOUNT_PATTERN,  # HKK MOTO format
    r'Celkova suma:\s*' + AMOUNT_PATTERN,  # OCR variant without accents
]

# DPH sadzby (20%, 10%, 0%)
DPH_SADZBA_PATTERN = r'(\d{1,2})[,\.]?0*\s*%'

# Názov dodávateľa (nasleduje po "Dodávateľ", "Supplier", atď.)
SUPPLIER_NAME_PATTERN = r'(?:Dodávateľ|Dodavatel|Supplier|Predávajúci):?\s*([A-Za-zÀ-ž0-9\s\.,\-]+?)(?:\n|IČO|DIČ)'


def extract_ico(text, blacklist=None):
    """
    Extrahuje IČO z textu.

    Args:
        text: Text na spracovanie
        blacklist: List IČO, ktoré sa majú preskočiť (napr. vlastná firma)

    Returns:
        IČO alebo None
    """
    if blacklist is None:
        blacklist = []

    # Normalizuj blacklist (odstráň medzery a nečíselné znaky)
    normalized_blacklist = [re.sub(r'[^0-9]', '', str(ico)) for ico in blacklist if ico]

    # Hľadaj všetky výskyty IČO
    for match in re.finditer(ICO_PATTERN, text, re.IGNORECASE):
        ico = match.group(1)
        normalized_ico = re.sub(r'[^0-9]', '', ico)

        # Preskočí, ak je v blackliste
        if normalized_ico not in normalized_blacklist:
            return ico

    return None


def extract_dic(text, blacklist=None):
    """
    Extrahuje DIČ z textu.

    Args:
        text: Text na spracovanie
        blacklist: List DIČ, ktoré sa majú preskočiť (napr. vlastná firma)

    Returns:
        DIČ alebo None
    """
    if blacklist is None:
        blacklist = []

    # Normalizuj blacklist (odstráň medzery a nečíselné znaky)
    normalized_blacklist = [re.sub(r'[^0-9]', '', str(dic)) for dic in blacklist if dic]

    # Hľadaj všetky výskyty DIČ
    for match in re.finditer(DIC_PATTERN, text, re.IGNORECASE):
        dic = match.group(1)
        normalized_dic = re.sub(r'[^0-9]', '', dic)

        # Preskočí, ak je v blackliste
        if normalized_dic not in normalized_blacklist:
            return dic

    return None


def extract_ic_dph(text, blacklist=None):
    """
    Extrahuje IČ DPH z textu.

    Args:
        text: Text na spracovanie
        blacklist: List IČ DPH, ktoré sa majú preskočiť (napr. vlastná firma)

    Returns:
        IČ DPH alebo None
    """
    if blacklist is None:
        blacklist = []

    # Normalizuj blacklist (odstráň SK prefix, medzery a nečíselné znaky)
    normalized_blacklist = []
    for ic_dph in blacklist:
        if ic_dph:
            normalized = re.sub(r'[^0-9]', '', str(ic_dph).upper())
            normalized_blacklist.append(normalized)

    # Hľadaj všetky výskyty IČ DPH
    for match in re.finditer(IC_DPH_PATTERN, text, re.IGNORECASE):
        ic_dph = match.group(1)
        normalized_ic_dph = re.sub(r'[^0-9]', '', ic_dph.upper())

        # Preskočí, ak je v blackliste
        if normalized_ic_dph not in normalized_blacklist:
            return ic_dph

    return None


def extract_iban(text):
    """Extrahuje IBAN z textu"""
    match = re.search(IBAN_PATTERN, text, re.IGNORECASE)
    return match.group(1) if match else None


def extract_invoice_number(text):
    """Extrahuje číslo faktúry z textu"""
    for pattern in INVOICE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def extract_variabilny_symbol(text):
    """Extrahuje variabilný symbol z textu"""
    match = re.search(VARIABILNY_SYMBOL_PATTERN, text, re.IGNORECASE)
    return match.group(1) if match else None


def extract_konstantny_symbol(text):
    """Extrahuje konštantný symbol z textu"""
    match = re.search(KONSTANTNY_SYMBOL_PATTERN, text, re.IGNORECASE)
    return match.group(1) if match else None


def extract_datum_vyhotovenia(text):
    """Extrahuje dátum vyhotovenia z textu"""
    for pattern in DATUM_VYHOTOVENIA_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            day, month, year = match.group(1), match.group(2), match.group(3)
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    return None


def extract_datum_splatnosti(text):
    """Extrahuje dátum splatnosti z textu"""
    for pattern in DATUM_SPLATNOSTI_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            day, month, year = match.group(1), match.group(2), match.group(3)
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    return None


def extract_datum_dodania(text):
    """Extrahuje dátum dodania z textu"""
    for pattern in DATUM_DODANIA_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            day, month, year = match.group(1), match.group(2), match.group(3)
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    return None


def normalize_amount(amount_str):
    """Normalizuje sumu zo string na float"""
    if not amount_str:
        return None
    # Odstráň medzery a €
    amount_str = amount_str.replace(' ', '').replace('\u00a0', '').replace('€', '')
    # Nahraď čiarku bodkou
    amount_str = amount_str.replace(',', '.')
    try:
        return float(amount_str)
    except ValueError:
        return None


def extract_suma_bez_dph(text):
    """Extrahuje sumu bez DPH z textu"""
    for pattern in SUMA_BEZ_DPH_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return normalize_amount(match.group(1))
    return None


def extract_suma_s_dph(text):
    """Extrahuje sumu s DPH z textu"""
    for pattern in SUMA_S_DPH_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return normalize_amount(match.group(1))
    return None


def extract_dph_rozpis(text):
    """
    Extrahuje DPH rozpis z textu podľa aktuálnych slovenských sadzieb.
    Hľadá vzory ako "20% 275,00 55,00" a mapuje na pevné sadzby: 0%, 5%, 19%, 23%

    Returns:
        Dictionary s pevnými sadzbami DPH:
        {
            0: {'zaklad_dph': 0, 'suma_dph': 0},
            5: {'zaklad_dph': 0, 'suma_dph': 0},
            19: {'zaklad_dph': 0, 'suma_dph': 0},
            23: {'zaklad_dph': 0, 'suma_dph': 0}
        }
    """
    # Aktuálne platné sadzby DPH na Slovensku
    VALID_RATES = [0, 5, 19, 23]

    # Inicializácia prázdneho rozpisu
    dph_rozpis = {}
    for rate in VALID_RATES:
        dph_rozpis[rate] = {'zaklad_dph': 0, 'suma_dph': 0}

    # Hľadáme riadky s DPH rozpisom
    # Pattern: sadzba% zaklad suma_dph
    pattern = r'(\d{1,2})[,\.]?0*\s*%\s*' + AMOUNT_PATTERN + r'\s*' + AMOUNT_PATTERN

    matches = re.finditer(pattern, text, re.IGNORECASE)
    for match in matches:
        extracted_rate = float(match.group(1))
        zaklad = normalize_amount(match.group(2))
        suma = normalize_amount(match.group(3))

        if zaklad and suma:
            # Mapovanie extrahovanej sadzby na najbližšiu platnú sadzbu
            mapped_rate = min(VALID_RATES, key=lambda x: abs(x - extracted_rate))

            # Pre debug: vypíš, ak sa sadzba mapuje na inú hodnotu
            if extracted_rate != mapped_rate:
                print(f"[INFO] DPH sadzba {extracted_rate}% bola mapovaná na {mapped_rate}%")

            # Akumulácia hodnôt (v prípade viacerých riadkov s rovnakou sadzbou)
            dph_rozpis[mapped_rate]['zaklad_dph'] += zaklad
            dph_rozpis[mapped_rate]['suma_dph'] += suma

    return dph_rozpis


def extract_supplier_name(text):
    """Extrahuje názov dodávateľa z textu"""
    match = re.search(SUPPLIER_NAME_PATTERN, text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return None


def is_invoice(text):
    """Zistí, či je dokument faktúra"""
    keywords = [
        "faktúra", "faktura", "invoice", "счет-фактура", "facture", "fattura",
        # OCR varianty a časté chyby
        "faktora",  # 'o' namiesto 'u'
        "faktnra",  # 'n' namiesto 'u'
        "fakiura",  # 'i' namiesto 't'
        "fakt0ra",  # '0' namiesto 'u'
        "faktur4",  # '4' namiesto 'a'
        "f4ktura",  # '4' namiesto 'a'
    ]
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in keywords)
