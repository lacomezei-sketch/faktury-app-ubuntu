import React, { useState, useEffect } from 'react';
import { getFakturyDetail, updateFaktury, validateFaktury, extractFakturyData, applyTemplate, searchPartners } from '../api/client';
import DPHTable from './DPHTable';
import PageReorder from './PageReorder';
import PDFSelector from './PDFSelector';
import './ValidationPanel.css';

// Pomocná funkcia na konverziu slovenského dátumu na ISO formát (YYYY-MM-DD)
const parseDate = (dateString) => {
  if (!dateString || typeof dateString !== 'string') return dateString;

  // Odstráň whitespace
  const cleaned = dateString.trim();

  // Už je v ISO formáte? (YYYY-MM-DD)
  if (/^\d{4}-\d{2}-\d{2}$/.test(cleaned)) {
    return cleaned;
  }

  // Slovenské formáty: DD.MM.YYYY, DD. MM. YYYY, DD/MM/YYYY, DD-MM-YYYY
  const patterns = [
    /^(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})$/, // 31. 10. 2025 alebo 31.10.2025
    /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/,        // 31/10/2025
    /^(\d{1,2})-(\d{1,2})-(\d{4})$/           // 31-10-2025
  ];

  for (const pattern of patterns) {
    const match = cleaned.match(pattern);
    if (match) {
      const day = match[1].padStart(2, '0');
      const month = match[2].padStart(2, '0');
      const year = match[3];
      return `${year}-${month}-${day}`;
    }
  }

  // Ak žiadny pattern nezapadol, vráť originál
  return dateString;
};

function ValidationPanel({ faktura, onComplete, onBack }) {
  const [loading, setLoading] = useState(true);
  const [extracting, setExtracting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [data, setData] = useState(null);
  const [showPageReorder, setShowPageReorder] = useState(false);
  const [activeField, setActiveField] = useState(null);
  const [templateAvailable, setTemplateAvailable] = useState(false);
  const [partnerSearchResults, setPartnerSearchResults] = useState([]);
  const [showPartnerDropdown, setShowPartnerDropdown] = useState(false);
  const [partnerSearchField, setPartnerSearchField] = useState(null);
  const [formData, setFormData] = useState({
    supplier_name: '',
    ico: '',
    dic: '',
    ic_dph: '',
    iban: '',
    invoice_number: '',
    variabilny_symbol: '',
    datum_vyhotovenia: '',
    datum_splatnosti: '',
    datum_dodania: '',
    suma_bez_dph: '',
    suma_s_dph: '',
    suma_dph_total: '',
    dph_rozpis: {},
  });
  const [originalData, setOriginalData] = useState(null);
  const [validationState, setValidationState] = useState({
    isValid: false,
    errors: [],
    warnings: [],
    missingFields: [],
    hasChanges: false,
    changedFields: []
  });

  useEffect(() => {
    loadFakturyDetail();
  }, [faktura.id]);

  // Validácia formulára
  useEffect(() => {
    const validateForm = () => {
      const errors = [];
      const warnings = [];
      const missingFields = [];
      const changedFields = [];

      // Povinné polia
      const requiredFields = {
        ico: 'IČO',
        invoice_number: 'Číslo faktúry',
        datum_vyhotovenia: 'Dátum vyhotovenia',
        datum_splatnosti: 'Dátum splatnosti',
        suma_bez_dph: 'Suma bez DPH',
        suma_s_dph: 'Suma s DPH',
      };

      // Kontrola povinných polí
      for (const [field, label] of Object.entries(requiredFields)) {
        if (!formData[field] || formData[field].toString().trim() === '') {
          missingFields.push(label);
        }
      }

      // Kontrola DPH rozpisu
      const dphHasValues = formData.dph_rozpis && typeof formData.dph_rozpis === 'object' &&
        Object.values(formData.dph_rozpis).some(item =>
          (item.zaklad_dph && item.zaklad_dph > 0) || (item.suma_dph && item.suma_dph > 0)
        );
      if (!dphHasValues) {
        warnings.push('DPH rozpis nie je vyplnený');
      }

      // Kontrola číselných hodnôt
      if (formData.suma_bez_dph && formData.suma_s_dph) {
        const bezDph = parseFloat(formData.suma_bez_dph);
        const sDph = parseFloat(formData.suma_s_dph);
        const dphTotal = parseFloat(formData.suma_dph_total || 0);

        // Kontrola, či suma s DPH = suma bez DPH + DPH total
        const expectedTotal = bezDph + dphTotal;
        const difference = Math.abs(sDph - expectedTotal);

        if (difference > 0.02) {
          errors.push(`Nesedí súčet: ${bezDph.toFixed(2)} + ${dphTotal.toFixed(2)} = ${expectedTotal.toFixed(2)}, ale suma s DPH je ${sDph.toFixed(2)}`);
        }
      }

      // Validácia IČO (musí byť 8 číslic)
      if (formData.ico && !/^\d{8}$/.test(formData.ico.trim())) {
        warnings.push('IČO by malo mať 8 číslic');
      }

      // Zistenie zmenených polí (pre tracking korektúr)
      const hasChanges = originalData && JSON.stringify(formData) !== JSON.stringify(originalData);
      if (hasChanges && originalData) {
        for (const field in formData) {
          if (field === 'dph_rozpis') {
            // Špeciálna kontrola pre DPH rozpis
            if (JSON.stringify(formData[field]) !== JSON.stringify(originalData[field])) {
              changedFields.push({ field: 'dph_rozpis', oldValue: originalData[field], newValue: formData[field] });
            }
          } else if (formData[field] !== originalData[field]) {
            changedFields.push({
              field,
              label: requiredFields[field] || field,
              oldValue: originalData[field],
              newValue: formData[field]
            });
          }
        }
      }

      // DÔLEŽITÉ: Schváliť možno LEN ak:
      // 1. Sú vyplnené všetky povinné polia
      // 2. Nie sú žiadne chyby
      // 3. NEBOLI robené žiadne manuálne úpravy (hasChanges === false)
      const canApprove = missingFields.length === 0 && errors.length === 0 && !hasChanges;

      // Aktualizácia validation state
      setValidationState({
        isValid: canApprove,
        errors,
        warnings,
        missingFields,
        hasChanges,
        changedFields
      });
    };

    validateForm();
  }, [formData, originalData]);

  const loadFakturyDetail = async () => {
    try {
      setLoading(true);
      const detail = await getFakturyDetail(faktura.id);
      setData(detail);

      // Nastav dostupnosť šablóny
      setTemplateAvailable(detail.template_available || false);

      // Konverzia starého array formátu DPH rozpisu na nový object formát
      const convertDphRozpis = (rozpis) => {
        const VAT_RATES = [0, 5, 19, 23];

        // Ak je už object, vráť ho
        if (rozpis && !Array.isArray(rozpis) && typeof rozpis === 'object') {
          return rozpis;
        }

        // Inicializácia prázdneho object formátu
        const result = {};
        VAT_RATES.forEach(rate => {
          result[rate] = { zaklad_dph: 0, suma_dph: 0 };
        });

        // Konverzia z array formátu
        if (Array.isArray(rozpis) && rozpis.length > 0) {
          rozpis.forEach(item => {
            // Mapovanie na najbližšiu platnú sadzbu
            const extractedRate = item.sadzba_dph || item.sadzba || 0;
            const mappedRate = VAT_RATES.reduce((prev, curr) =>
              Math.abs(curr - extractedRate) < Math.abs(prev - extractedRate) ? curr : prev
            );

            result[mappedRate] = {
              zaklad_dph: item.zaklad_dph || item.zaklad || 0,
              suma_dph: item.suma_dph || item.suma || 0
            };
          });
        }

        return result;
      };

      // Populate form - konvertuj dátumy na ISO formát
      const loadedData = {
        supplier_name: detail.supplier_name || '',
        ico: detail.ico || '',
        dic: detail.dic || '',
        ic_dph: detail.ic_dph || '',
        iban: detail.iban || '',
        invoice_number: detail.invoice_number || '',
        variabilny_symbol: detail.variabilny_symbol || '',
        datum_vyhotovenia: parseDate(detail.datum_vyhotovenia || ''),
        datum_splatnosti: parseDate(detail.datum_splatnosti || ''),
        datum_dodania: parseDate(detail.datum_dodania || ''),
        suma_bez_dph: detail.suma_bez_dph || '',
        suma_s_dph: detail.suma_s_dph || '',
        suma_dph_total: detail.suma_dph_total || '',
        dph_rozpis: convertDphRozpis(detail.dph_rozpis),
      };
      setFormData(loadedData);
      setOriginalData(loadedData);
    } catch (error) {
      alert('Chyba pri načítavaní detailu: ' + error.message);
    } finally {
      setLoading(false);
    }
  };

  const handleExtract = async () => {
    try {
      setExtracting(true);
      await extractFakturyData(faktura.id);
      alert('Extrahovanie dokončené!');
      await loadFakturyDetail();
    } catch (error) {
      alert('Chyba pri extrahovaní: ' + (error.response?.data?.message || error.message));
    } finally {
      setExtracting(false);
    }
  };

  const handleApplyTemplate = async () => {
    try {
      setExtracting(true);
      const result = await applyTemplate(faktura.id);

      if (result.status === 'success') {
        let message = `✅ Šablóna aplikovaná!\n\nExtrahovaných ${result.fields_count} polí od partnera ${result.partner_name}.`;

        if (result.warnings && result.warnings.length > 0) {
          message += '\n\n⚠️ VAROVANIA:\n' + result.warnings.join('\n');
        }

        if (result.errors && result.errors.length > 0) {
          message += '\n\n❌ CHYBY:\n' + result.errors.join('\n');
        }

        message += '\n\nSkontroluj údaje a v prípade potreby ich oprav manuálne.';

        alert(message);

        // Načítaj detail a konvertuj dátumy
        await loadFakturyDetail();

        // Konvertuj dátumy po načítaní
        setFormData((prev) => ({
          ...prev,
          datum_vyhotovenia: parseDate(prev.datum_vyhotovenia),
          datum_splatnosti: parseDate(prev.datum_splatnosti),
          datum_dodania: parseDate(prev.datum_dodania)
        }));
      } else {
        alert('Chyba pri aplikovaní šablóny: ' + (result.message || 'Neznáma chyba'));
      }
    } catch (error) {
      const errorMsg = error.response?.data?.message || error.message;
      if (error.response?.data?.template_available === false) {
        alert('Šablóna nie je dostupná.\n\n' + errorMsg + '\n\nPoužite interaktívny výber (označte polia v PDF).');
      } else {
        alert('Chyba pri aplikovaní šablóny: ' + errorMsg);
      }
    } finally {
      setExtracting(false);
    }
  };

  const handleInputChange = (field, value) => {
    setFormData((prev) => ({
      ...prev,
      [field]: value,
    }));
  };

  const handleDPHChange = (dphRozpis) => {
    // Bezpečnostná kontrola - teraz akceptujeme object namiesto array
    if (!dphRozpis || typeof dphRozpis !== 'object') {
      console.error('handleDPHChange: dphRozpis nie je objekt', dphRozpis);
      return;
    }

    // Recalculate suma_dph_total z object formátu
    const total = Object.values(dphRozpis).reduce(
      (sum, item) => sum + (parseFloat(item.suma_dph) || 0),
      0
    );

    setFormData((prev) => ({
      ...prev,
      dph_rozpis: dphRozpis,
      suma_dph_total: total.toFixed(2),
    }));
  };

  // Oracle partner search - ENTER na identifikátoroch
  const handlePartnerSearch = async (field, value) => {
    if (!value || value.trim().length < 2) {
      setShowPartnerDropdown(false);
      return;
    }

    try {
      const response = await searchPartners(field, value.trim());

      if (response.status === 'success' && response.results.length > 0) {
        setPartnerSearchResults(response.results);
        setPartnerSearchField(field);
        setShowPartnerDropdown(true);

        // Ak je presne jeden výsledok a nie je to search podľa názvu, automaticky ho aplikuj
        if (response.results.length === 1 && field !== 'supplier_name') {
          await handleSelectPartner(response.results[0]);
          setShowPartnerDropdown(false);
        }
      } else {
        setShowPartnerDropdown(false);
        alert(`Partner nenájdený v Oracle ERP pre ${field}: ${value}`);
      }
    } catch (error) {
      console.error('Chyba pri vyhľadávaní partnera:', error);
      alert('Chyba pri vyhľadávaní partnera: ' + (error.response?.data?.message || error.message));
      setShowPartnerDropdown(false);
    }
  };

  // Aplikuj vybraného partnera - autodoplnenie všetkých údajov
  const handleSelectPartner = async (partner) => {
    setFormData((prev) => ({
      ...prev,
      partner_id: partner.oracle_id,
      supplier_name: partner.name,
      ico: partner.ico || '',
      dic: partner.dic || '',
      ic_dph: partner.ic_dph || ''
    }));

    setShowPartnerDropdown(false);
    alert(`Partner nájdený a aplikovaný:\n${partner.name}\n(Oracle ID: ${partner.oracle_id})`);
  };

  // Event handler pre ENTER key
  const handleIdentifierKeyPress = async (field, value, event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      await handlePartnerSearch(field, value);
    }
  };

  const handleSave = async () => {
    try {
      setSaving(true);
      await updateFaktury(faktura.id, {
        ...formData,
        operator: 'user', // TODO: Add user authentication
      });
      alert('Údaje uložené!');
      // Načítaj detail znova, aby sa aktualizoval templateAvailable
      await loadFakturyDetail();
    } catch (error) {
      alert('Chyba pri ukladaní: ' + (error.response?.data?.message || error.message));
    } finally {
      setSaving(false);
    }
  };

  const handleValidate = async (action) => {
    if (!confirm(`Naozaj chcete ${action === 'schvalena' ? 'schváliť' : 'odmietnuť'} túto faktúru?`)) {
      return;
    }

    try {
      const response = await validateFaktury(faktura.id, action);

      // Skontroluj, či bola aktivovaná automatika
      if (response.automatika_enabled) {
        alert(response.message || 'Faktúra schválená! Partner dosiahol 10 faktúr bez chyby - automatika aktivovaná.');
      } else {
        alert('Faktúra ' + (action === 'schvalena' ? 'schválená' : 'odmietnutá') + '!');
      }

      if (onComplete) {
        onComplete();
      }
    } catch (error) {
      alert('Chyba: ' + (error.response?.data?.message || error.message));
    }
  };

  const handlePageReordered = () => {
    setShowPageReorder(false);
    // Refresh iframe to show reordered PDF
    const iframe = document.querySelector('.pdf-iframe');
    if (iframe) {
      iframe.src = iframe.src;
    }
  };

  const handleTextExtracted = (fieldName, text, ocrResult) => {
    // Pre dátumové polia - konvertuj na ISO formát
    let processedText = text;
    if (fieldName.includes('datum')) {
      processedText = parseDate(text);
    }

    // Aktualizuj príslušné pole v formData s extrahovaným textom
    setFormData((prev) => ({
      ...prev,
      [fieldName]: processedText,
    }));
    // Zruš aktívne pole
    setActiveField(null);

    // Zobraz notifikáciu
    let message = `✅ Text bol úspešne extrahovaný a vložený do poľa "${fieldName}"`;

    // Ak sa konvertoval dátum, ukáž info
    if (fieldName.includes('datum') && text !== processedText) {
      message += `\n(Konvertované: "${text}" → "${processedText}")`;
    }

    // Ak sa šablóna uložila, pridaj info
    if (ocrResult && ocrResult.template_saved) {
      message += `\n\n📋 Šablóna partnera bola aktualizovaná!`;
      if (ocrResult.partner_oracle_id) {
        message += `\n(Partner ID: ${ocrResult.partner_oracle_id})`;
      }
      // Aktualizuj templateAvailable
      setTemplateAvailable(true);
    }

    alert(message);
  };

  if (loading) {
    return <div className="loading">Načítavam...</div>;
  }

  return (
    <div className="validation-panel">
      <div className="panel-header">
        <button onClick={onBack} className="back-btn">
          ← Späť
        </button>
        <h2>Validácia faktúry #{faktura.id}</h2>
        <button
          onClick={handleExtract}
          disabled={extracting}
          className="extract-btn"
        >
          {extracting ? 'Extrahujem...' : (formData.invoice_number ? '🔄 Extrahovať znova' : 'Extrahovať údaje')}
        </button>
        <button
          onClick={handleApplyTemplate}
          disabled={extracting || !templateAvailable}
          className="template-btn"
          title={
            !templateAvailable
              ? 'Šablóna nie je dostupná - partner ešte nemá uloženú šablónu. Označte polia manuálne a šablóna sa vytvorí automaticky.'
              : 'Použije uloženú šablónu od partnera'
          }
        >
          {extracting ? 'Aplikujem...' : '🎯 Použiť šablónu'}
        </button>
      </div>

      <div className="panel-content">
        <div className="pdf-preview">
          <h3>Náhľad faktúry</h3>
          <p className="preview-filename">Súbor: {faktura.file_name}</p>
          <div className="pdf-viewer-container">
            <PDFSelector
              fakturaId={faktura.id}
              fileName={faktura.file_name}
              activeField={activeField}
              onTextExtracted={handleTextExtracted}
              onReorderPages={() => setShowPageReorder(true)}
            />
          </div>
        </div>

        <div className="fields-editor">
          <h3>Extrahované údaje</h3>

          <div className="form-section">
            <h4>Dodávateľ</h4>
            <div className="form-grid">
              <div className="form-field">
                <label>IČO * {activeField === 'ico' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.ico}
                  onChange={(e) => handleInputChange('ico', e.target.value)}
                  onFocus={() => setActiveField('ico')}
                  onKeyPress={(e) => handleIdentifierKeyPress('ico', formData.ico, e)}
                  className={`${activeField === 'ico' ? 'active-field' : ''} ${!formData.ico || formData.ico.trim() === '' ? 'empty-field' : ''}`}
                  title="Vyplňte IČO a stlačte ENTER pre vyhľadanie v Oracle ERP"
                />
              </div>
              <div className="form-field">
                <label>DIČ {activeField === 'dic' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.dic}
                  onChange={(e) => handleInputChange('dic', e.target.value)}
                  onFocus={() => setActiveField('dic')}
                  onKeyPress={(e) => handleIdentifierKeyPress('dic', formData.dic, e)}
                  className={`${activeField === 'dic' ? 'active-field' : ''} ${!formData.dic || formData.dic.trim() === '' ? 'empty-field' : ''}`}
                  title="Vyplňte DIČ a stlačte ENTER pre vyhľadanie v Oracle ERP"
                />
              </div>
              <div className="form-field">
                <label>IČ DPH {activeField === 'ic_dph' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.ic_dph}
                  onChange={(e) => handleInputChange('ic_dph', e.target.value)}
                  onFocus={() => setActiveField('ic_dph')}
                  onKeyPress={(e) => handleIdentifierKeyPress('ic_dph', formData.ic_dph, e)}
                  className={`${activeField === 'ic_dph' ? 'active-field' : ''} ${!formData.ic_dph || formData.ic_dph.trim() === '' ? 'empty-field' : ''}`}
                  title="Vyplňte IČ DPH a stlačte ENTER pre vyhľadanie v Oracle ERP"
                />
              </div>
              <div className="form-field full-width partner-search-field">
                <label>Názov dodávateľa {activeField === 'supplier_name' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.supplier_name}
                  onChange={(e) => handleInputChange('supplier_name', e.target.value)}
                  onFocus={() => setActiveField('supplier_name')}
                  onKeyPress={(e) => handleIdentifierKeyPress('supplier_name', formData.supplier_name, e)}
                  className={`${activeField === 'supplier_name' ? 'active-field' : ''} ${!formData.supplier_name || formData.supplier_name.trim() === '' ? 'empty-field' : ''}`}
                  title="Vyplňte názov a stlačte ENTER pre vyhľadanie v Oracle ERP"
                />
                {showPartnerDropdown && partnerSearchField === 'supplier_name' && (
                  <div className="partner-dropdown">
                    <div className="partner-dropdown-header">
                      Nájdené partneri ({partnerSearchResults.length}):
                    </div>
                    {partnerSearchResults.map((partner) => (
                      <div
                        key={partner.oracle_id}
                        className="partner-dropdown-item"
                        onClick={() => handleSelectPartner(partner)}
                      >
                        <div className="partner-name">{partner.name}</div>
                        <div className="partner-details">
                          IČO: {partner.ico || '-'} | DIČ: {partner.dic || '-'} | Oracle ID: {partner.oracle_id}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <div className="form-field full-width">
                <label>IBAN {activeField === 'iban' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.iban}
                  onChange={(e) => handleInputChange('iban', e.target.value)}
                  onFocus={() => setActiveField('iban')}
                  className={`${activeField === 'iban' ? 'active-field' : ''} ${!formData.iban || formData.iban.trim() === '' ? 'empty-field' : ''}`}
                />
              </div>
            </div>
          </div>

          <div className="form-section">
            <h4>Faktúra</h4>
            <div className="form-grid">
              <div className="form-field">
                <label>Číslo faktúry {activeField === 'invoice_number' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.invoice_number}
                  onChange={(e) => handleInputChange('invoice_number', e.target.value)}
                  onFocus={() => setActiveField('invoice_number')}
                  className={`${activeField === 'invoice_number' ? 'active-field' : ''} ${!formData.invoice_number || formData.invoice_number.trim() === '' ? 'empty-field' : ''}`}
                />
              </div>
              <div className="form-field">
                <label>Variabilný symbol {activeField === 'variabilny_symbol' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="text"
                  value={formData.variabilny_symbol}
                  onChange={(e) => handleInputChange('variabilny_symbol', e.target.value)}
                  onFocus={() => setActiveField('variabilny_symbol')}
                  className={`${activeField === 'variabilny_symbol' ? 'active-field' : ''} ${!formData.variabilny_symbol || formData.variabilny_symbol.trim() === '' ? 'empty-field' : ''}`}
                />
              </div>
            </div>
          </div>

          <div className="form-section">
            <h4>Dátumy</h4>
            <div className="form-grid">
              <div className="form-field">
                <label>Dátum vyhotovenia {activeField === 'datum_vyhotovenia' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="date"
                  value={formData.datum_vyhotovenia}
                  onChange={(e) => handleInputChange('datum_vyhotovenia', e.target.value)}
                  onFocus={() => setActiveField('datum_vyhotovenia')}
                  className={`${activeField === 'datum_vyhotovenia' ? 'active-field' : ''} ${!formData.datum_vyhotovenia ? 'empty-field' : ''}`}
                />
              </div>
              <div className="form-field">
                <label>Dátum splatnosti {activeField === 'datum_splatnosti' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="date"
                  value={formData.datum_splatnosti}
                  onChange={(e) => handleInputChange('datum_splatnosti', e.target.value)}
                  onFocus={() => setActiveField('datum_splatnosti')}
                  className={`${activeField === 'datum_splatnosti' ? 'active-field' : ''} ${!formData.datum_splatnosti ? 'empty-field' : ''}`}
                />
              </div>
              <div className="form-field">
                <label>Dátum dodania {activeField === 'datum_dodania' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="date"
                  value={formData.datum_dodania}
                  onChange={(e) => handleInputChange('datum_dodania', e.target.value)}
                  onFocus={() => setActiveField('datum_dodania')}
                  className={`${activeField === 'datum_dodania' ? 'active-field' : ''} ${!formData.datum_dodania ? 'empty-field' : ''}`}
                />
              </div>
            </div>
          </div>

          <div className="form-section">
            <DPHTable
              dphRozpis={formData.dph_rozpis}
              onChange={handleDPHChange}
            />
          </div>

          <div className="form-section">
            <h4>Sumy</h4>
            <div className="form-grid">
              <div className="form-field">
                <label>Celkom bez DPH (€) {activeField === 'suma_bez_dph' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="number"
                  step="0.01"
                  value={formData.suma_bez_dph}
                  onChange={(e) => handleInputChange('suma_bez_dph', e.target.value)}
                  onFocus={() => setActiveField('suma_bez_dph')}
                  className={`${activeField === 'suma_bez_dph' ? 'active-field' : ''} ${!formData.suma_bez_dph || formData.suma_bez_dph === '' ? 'empty-field' : ''}`}
                />
              </div>
              <div className="form-field">
                <label>DPH spolu (€)</label>
                <input
                  type="number"
                  step="0.01"
                  value={formData.suma_dph_total}
                  readOnly
                  className="readonly"
                />
              </div>
              <div className="form-field">
                <label>Celkom s DPH (€) {activeField === 'suma_s_dph' && <span className="active-field-indicator">✓ Aktívne</span>}</label>
                <input
                  type="number"
                  step="0.01"
                  value={formData.suma_s_dph}
                  onChange={(e) => handleInputChange('suma_s_dph', e.target.value)}
                  onFocus={() => setActiveField('suma_s_dph')}
                  className={`${activeField === 'suma_s_dph' ? 'active-field' : ''} ${!formData.suma_s_dph || formData.suma_s_dph === '' ? 'empty-field' : ''}`}
                />
              </div>
            </div>
          </div>

          {/* Validation Messages */}
          {(validationState.hasChanges || validationState.missingFields.length > 0 || validationState.errors.length > 0 || validationState.warnings.length > 0) && (
            <div className="validation-messages">
              {validationState.hasChanges && (
                <div className="validation-box validation-info">
                  <strong>ℹ️ Boli vykonané manuálne úpravy:</strong>
                  <ul>
                    {validationState.changedFields.map((change, idx) => {
                      // Konvertuj hodnoty na string (pre objekty použij JSON)
                      const formatValue = (val) => {
                        if (val === null || val === undefined) return '';
                        if (typeof val === 'object') return JSON.stringify(val);
                        return String(val);
                      };

                      return (
                        <li key={idx}>
                          <strong>{change.label || change.field}:</strong> "{formatValue(change.oldValue)}" → "{formatValue(change.newValue)}"
                        </li>
                      );
                    })}
                  </ul>
                  <p style={{marginTop: '10px', marginBottom: 0, fontStyle: 'italic'}}>
                    Použite tlačidlo "Uložiť zmeny". Zmeny sa zaznamenajú pre zlepšenie automatickej extrakcie.
                  </p>
                </div>
              )}

              {validationState.missingFields.length > 0 && (
                <div className="validation-box validation-missing">
                  <strong>⚠️ Chýbajúce povinné polia:</strong>
                  <ul>
                    {validationState.missingFields.map((field, idx) => (
                      <li key={idx}>{field}</li>
                    ))}
                  </ul>
                </div>
              )}

              {validationState.errors.length > 0 && (
                <div className="validation-box validation-error">
                  <strong>❌ Chyby:</strong>
                  <ul>
                    {validationState.errors.map((error, idx) => (
                      <li key={idx}>{error}</li>
                    ))}
                  </ul>
                </div>
              )}

              {validationState.warnings.length > 0 && (
                <div className="validation-box validation-warning">
                  <strong>⚠️ Upozornenia:</strong>
                  <ul>
                    {validationState.warnings.map((warning, idx) => (
                      <li key={idx}>{warning}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <div className="action-section">
            <button
              onClick={handleSave}
              disabled={saving}
              className="btn btn-save"
            >
              {saving ? 'Ukladám...' : 'Uložiť zmeny'}
            </button>
            <button
              onClick={() => handleValidate('schvalena')}
              className="btn btn-approve"
              disabled={!validationState.isValid}
              title={
                validationState.hasChanges
                  ? 'Nemožno schváliť - boli robené manuálne úpravy. Použite "Uložiť zmeny".'
                  : validationState.missingFields.length > 0
                  ? 'Nemožno schváliť - chýbajú povinné polia'
                  : validationState.errors.length > 0
                  ? 'Nemožno schváliť - opravte chyby'
                  : 'Schváliť automaticky extrahované údaje'
              }
            >
              ✓ Schváliť
            </button>
            <button
              onClick={() => handleValidate('odmietnuta')}
              className="btn btn-reject"
              title="Odmietnuť faktúru"
            >
              ✕ Odmietnuť
            </button>
          </div>
        </div>
      </div>

      {showPageReorder && (
        <PageReorder
          fakturaId={faktura.id}
          onReordered={handlePageReordered}
          onClose={() => setShowPageReorder(false)}
        />
      )}
    </div>
  );
}

export default ValidationPanel;
