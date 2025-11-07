import React from 'react';
import './DPHTable.css';

// Pomocná funkcia na formátovanie číselných hodnôt na 2 desatinné miesta
const formatNumber = (value) => {
  if (!value && value !== 0) return '0.00';
  const num = parseFloat(value);
  return isNaN(num) ? '0.00' : num.toFixed(2);
};

function DPHTable({ dphRozpis = {}, onChange, activeField, onFieldFocus }) {
  // Pevné sadzby DPH podľa aktuálneho zákona
  const VAT_RATES = [0, 5, 19, 23];

  // Konverzia starého formátu (array) na nový formát (object) pre backwards compatibility
  React.useEffect(() => {
    if (Array.isArray(dphRozpis)) {
      const converted = {};
      VAT_RATES.forEach(rate => {
        converted[rate] = { zaklad_dph: 0, suma_dph: 0 };
      });

      // Mapovanie existujúcich hodnôt
      dphRozpis.forEach(item => {
        const rate = item.sadzba_dph;
        if (VAT_RATES.includes(rate)) {
          converted[rate] = {
            zaklad_dph: item.zaklad_dph || 0,
            suma_dph: item.suma_dph || 0
          };
        }
      });

      onChange(converted);
    } else if (!dphRozpis || Object.keys(dphRozpis).length === 0) {
      // Inicializácia prázdnej tabuľky
      const initial = {};
      VAT_RATES.forEach(rate => {
        initial[rate] = { zaklad_dph: 0, suma_dph: 0 };
      });
      onChange(initial);
    }
  }, []);

  // Zabezpečenie, že dphRozpis má správny formát
  const ensureFormat = (data) => {
    if (!data || typeof data !== 'object') {
      const initial = {};
      VAT_RATES.forEach(rate => {
        initial[rate] = { zaklad_dph: 0, suma_dph: 0 };
      });
      return initial;
    }
    return data;
  };

  const rozpisData = ensureFormat(dphRozpis);

  const handleChange = (rate, field, value) => {
    const numValue = parseFloat(value) || 0;
    const updatedRozpis = { ...rozpisData };

    if (!updatedRozpis[rate]) {
      updatedRozpis[rate] = { zaklad_dph: 0, suma_dph: 0 };
    }

    updatedRozpis[rate] = { ...updatedRozpis[rate], [field]: numValue };

    // Auto-kalkulácia suma_dph pri zmene zaklad_dph
    if (field === 'zaklad_dph') {
      const zaklad = numValue;
      updatedRozpis[rate].suma_dph = parseFloat((zaklad * rate / 100).toFixed(2));
    }

    onChange(updatedRozpis);
  };

  const calculateTotal = () => {
    const total = VAT_RATES.reduce((sum, rate) => {
      const suma = rozpisData[rate]?.suma_dph || 0;
      return sum + parseFloat(suma);
    }, 0);
    return total.toFixed(2);
  };

  return (
    <div className="dph-table-container">
      <h3>DPH Rozpis</h3>

      <table className="dph-table-fixed">
        <thead>
          <tr>
            <th className="dph-label-col">Sadzba DPH</th>
            {VAT_RATES.map(rate => (
              <th key={`header-${rate}`} className="dph-rate-col">{rate}%</th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <td className="dph-label-col">Základ DPH (€)</td>
            {VAT_RATES.map(rate => {
              const zaklad = rozpisData[rate]?.zaklad_dph || 0;
              const fieldName = `dph_${rate}_zaklad`;
              const isActive = activeField === fieldName;
              return (
                <td key={`zaklad-${rate}`} className="dph-value-col">
                  {isActive && <span className="active-field-indicator" style={{fontSize: '10px'}}>✓ Aktívne</span>}
                  <input
                    type="text"
                    value={formatNumber(zaklad)}
                    onChange={(e) => {
                      const value = e.target.value.replace(',', '.');
                      if (value === '' || !isNaN(parseFloat(value))) {
                        handleChange(rate, 'zaklad_dph', value);
                      }
                    }}
                    onFocus={() => onFieldFocus && onFieldFocus(fieldName)}
                    onBlur={(e) => {
                      // Pri strate focusu znovu naformátuj na 2 desatinné miesta
                      const num = parseFloat(e.target.value) || 0;
                      handleChange(rate, 'zaklad_dph', num.toFixed(2));
                    }}
                    className={`input-field ${isActive ? 'active-field' : ''}`}
                    title={`OCR pole: ${fieldName}`}
                  />
                </td>
              );
            })}
          </tr>
          <tr>
            <td className="dph-label-col">Suma DPH (€)</td>
            {VAT_RATES.map(rate => {
              const suma = rozpisData[rate]?.suma_dph || 0;
              const fieldName = `dph_${rate}_suma`;
              const isActive = activeField === fieldName;
              return (
                <td key={`suma-${rate}`} className="dph-value-col">
                  {isActive && <span className="active-field-indicator" style={{fontSize: '10px'}}>✓ Aktívne</span>}
                  <input
                    type="text"
                    value={formatNumber(suma)}
                    onChange={(e) => {
                      const value = e.target.value.replace(',', '.');
                      if (value === '' || !isNaN(parseFloat(value))) {
                        handleChange(rate, 'suma_dph', value);
                      }
                    }}
                    onFocus={() => onFieldFocus && onFieldFocus(fieldName)}
                    onBlur={(e) => {
                      // Pri strate focusu znovu naformátuj na 2 desatinné miesta
                      const num = parseFloat(e.target.value) || 0;
                      handleChange(rate, 'suma_dph', num.toFixed(2));
                    }}
                    className={`input-field dph-calculated ${isActive ? 'active-field' : ''}`}
                    title={`OCR pole: ${fieldName} (Automaticky vypočítané: Základ × Sadzba / 100)`}
                  />
                </td>
              );
            })}
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <td className="dph-label-col" style={{ fontWeight: 'bold' }}>
              DPH Spolu:
            </td>
            <td colSpan={4} style={{ fontWeight: 'bold', textAlign: 'center' }}>
              {calculateTotal()} €
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

export default DPHTable;
