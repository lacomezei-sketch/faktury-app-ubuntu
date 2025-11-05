import React from 'react';
import './DPHTable.css';

function DPHTable({ dphRozpis = {}, onChange }) {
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
              return (
                <td key={`zaklad-${rate}`} className="dph-value-col">
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={zaklad}
                    onChange={(e) => handleChange(rate, 'zaklad_dph', e.target.value)}
                    className="input-field"
                  />
                </td>
              );
            })}
          </tr>
          <tr>
            <td className="dph-label-col">Suma DPH (€)</td>
            {VAT_RATES.map(rate => {
              const suma = rozpisData[rate]?.suma_dph || 0;
              return (
                <td key={`suma-${rate}`} className="dph-value-col">
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={suma}
                    onChange={(e) => handleChange(rate, 'suma_dph', e.target.value)}
                    className="input-field dph-calculated"
                    title="Automaticky vypočítané: Základ × Sadzba / 100"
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
