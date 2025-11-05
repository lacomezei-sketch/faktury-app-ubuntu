import React from 'react';
import './DPHTable.css';

function DPHTable({ dphRozpis = [], onChange }) {
  const handleAddRow = () => {
    const newRow = {
      sadzba_dph: 20.0,
      zaklad_dph: 0.0,
      suma_dph: 0.0,
    };
    const currentRozpis = Array.isArray(dphRozpis) ? dphRozpis : [];
    console.log('handleAddRow: currentRozpis =', currentRozpis);
    console.log('handleAddRow: newRow =', newRow);
    const updatedRozpis = [...currentRozpis, newRow];
    console.log('handleAddRow: updatedRozpis =', updatedRozpis);
    onChange(updatedRozpis);
  };

  const handleDeleteRow = (index) => {
    const currentRozpis = Array.isArray(dphRozpis) ? dphRozpis : [];
    const updatedRozpis = currentRozpis.filter((_, i) => i !== index);
    onChange(updatedRozpis);
  };

  const handleChange = (index, field, value) => {
    const currentRozpis = Array.isArray(dphRozpis) ? dphRozpis : [];
    const updatedRozpis = [...currentRozpis];
    updatedRozpis[index][field] = parseFloat(value) || 0;

    // Auto-calculate suma_dph if zaklad_dph or sadzba_dph changed
    if (field === 'zaklad_dph' || field === 'sadzba_dph') {
      const zaklad = updatedRozpis[index].zaklad_dph;
      const sadzba = updatedRozpis[index].sadzba_dph;
      updatedRozpis[index].suma_dph = parseFloat((zaklad * sadzba / 100).toFixed(2));
    }

    onChange(updatedRozpis);
  };

  const calculateTotal = () => {
    const currentRozpis = Array.isArray(dphRozpis) ? dphRozpis : [];
    return currentRozpis.reduce((sum, item) => sum + (parseFloat(item.suma_dph) || 0), 0).toFixed(2);
  };

  return (
    <div className="dph-table-container">
      <h3>DPH Rozpis</h3>

      <table className="dph-table">
        <thead>
          <tr>
            <th>Sadzba DPH (%)</th>
            <th>Základ (€)</th>
            <th>Suma DPH (€)</th>
            <th>Akcie</th>
          </tr>
        </thead>
        <tbody>
          {(Array.isArray(dphRozpis) ? dphRozpis : []).map((item, index) => {
            console.log(`Render row ${index}:`, item);
            console.log(`  item.sadzba_dph type:`, typeof item.sadzba_dph, '=', item.sadzba_dph);
            console.log(`  item.zaklad_dph type:`, typeof item.zaklad_dph, '=', item.zaklad_dph);
            console.log(`  item.suma_dph type:`, typeof item.suma_dph, '=', item.suma_dph);

            // Bezpečná konverzia na číslo - VŽDY vrať primitívnu hodnotu
            const sadzba = typeof item.sadzba_dph === 'number' ? item.sadzba_dph : (parseFloat(item.sadzba_dph) || 0);
            const zaklad = typeof item.zaklad_dph === 'number' ? item.zaklad_dph : (parseFloat(item.zaklad_dph) || 0);
            const suma = typeof item.suma_dph === 'number' ? item.suma_dph : (parseFloat(item.suma_dph) || 0);

            console.log(`  Converted sadzba:`, typeof sadzba, '=', sadzba);
            console.log(`  Converted zaklad:`, typeof zaklad, '=', zaklad);
            console.log(`  Converted suma:`, typeof suma, '=', suma);

            return (
            <tr key={index}>
              <td>
                <input
                  type="number"
                  step="0.01"
                  value={sadzba}
                  onChange={(e) => handleChange(index, 'sadzba_dph', e.target.value)}
                  className="input-field"
                />
              </td>
              <td>
                <input
                  type="number"
                  step="0.01"
                  value={zaklad}
                  onChange={(e) => handleChange(index, 'zaklad_dph', e.target.value)}
                  className="input-field"
                />
              </td>
              <td>
                <input
                  type="number"
                  step="0.01"
                  value={suma}
                  onChange={(e) => handleChange(index, 'suma_dph', e.target.value)}
                  className="input-field"
                />
              </td>
              <td>
                <button
                  onClick={() => handleDeleteRow(index)}
                  className="delete-btn"
                  title="Vymazať riadok"
                >
                  ✕
                </button>
              </td>
            </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <td colSpan="2" style={{ textAlign: 'right', fontWeight: 'bold' }}>
              DPH Spolu:
            </td>
            <td colSpan="2" style={{ fontWeight: 'bold' }}>
              {calculateTotal()} €
            </td>
          </tr>
        </tfoot>
      </table>

      <button onClick={handleAddRow} className="add-row-btn">
        + Pridať DPH riadok
      </button>
    </div>
  );
}

export default DPHTable;
