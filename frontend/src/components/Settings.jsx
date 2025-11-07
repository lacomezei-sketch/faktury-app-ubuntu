import React, { useState, useEffect } from 'react';
import { getCompanySettings, updateCompanySettings } from '../api/client';
import './Settings.css';

function Settings({ onBack }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [formData, setFormData] = useState({
    company_name: '',
    ico: '',
    dic: '',
    ic_dph: '',
    address: ''
  });

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    try {
      setLoading(true);
      const response = await getCompanySettings();
      if (response.status === 'success' && response.data) {
        setFormData({
          company_name: response.data.company_name || '',
          ico: response.data.ico || '',
          dic: response.data.dic || '',
          ic_dph: response.data.ic_dph || '',
          address: response.data.address || ''
        });
      }
    } catch (error) {
      console.error('Chyba pri načítavaní nastavení:', error);
      alert('Chyba pri načítavaní nastavení: ' + (error.response?.data?.message || error.message));
    } finally {
      setLoading(false);
    }
  };

  const handleInputChange = (field, value) => {
    setFormData((prev) => ({
      ...prev,
      [field]: value
    }));
  };

  const handleSave = async () => {
    try {
      setSaving(true);
      const response = await updateCompanySettings(formData);
      if (response.status === 'success') {
        alert('✅ Nastavenia úspešne uložené!\n\nOd teraz sa pri automatickej extrakcii preskočia údaje Vašej firmy.');
      }
    } catch (error) {
      console.error('Chyba pri ukladaní nastavení:', error);
      alert('Chyba pri ukladaní nastavení: ' + (error.response?.data?.message || error.message));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="loading">Načítavam nastavenia...</div>;
  }

  return (
    <div className="settings-panel">
      <div className="settings-header">
        <button onClick={onBack} className="back-btn">
          ← Späť
        </button>
        <h2>Nastavenia aplikácie</h2>
      </div>

      <div className="settings-content">
        <div className="settings-section">
          <h3>Údaje vlastnej firmy (odberateľ)</h3>
          <p className="settings-description">
            Vyplňte údaje Vašej firmy. Tieto údaje budú ignorované pri automatickej extrakcii dodávateľa z faktúr.
            Systém tak nebude zamieňať dodávateľa s odberateľom.
          </p>

          <div className="form-section">
            <div className="form-grid">
              <div className="form-field full-width">
                <label>Názov firmy</label>
                <input
                  type="text"
                  value={formData.company_name}
                  onChange={(e) => handleInputChange('company_name', e.target.value)}
                  placeholder="napr. PosAm, spol. s r.o."
                  className="settings-input"
                />
              </div>

              <div className="form-field">
                <label>IČO</label>
                <input
                  type="text"
                  value={formData.ico}
                  onChange={(e) => handleInputChange('ico', e.target.value)}
                  placeholder="napr. 31365078"
                  className="settings-input"
                />
              </div>

              <div className="form-field">
                <label>DIČ</label>
                <input
                  type="text"
                  value={formData.dic}
                  onChange={(e) => handleInputChange('dic', e.target.value)}
                  placeholder="napr. 2020315440"
                  className="settings-input"
                />
              </div>

              <div className="form-field">
                <label>IČ DPH</label>
                <input
                  type="text"
                  value={formData.ic_dph}
                  onChange={(e) => handleInputChange('ic_dph', e.target.value)}
                  placeholder="napr. SK2020315440"
                  className="settings-input"
                />
              </div>

              <div className="form-field full-width">
                <label>Adresa</label>
                <input
                  type="text"
                  value={formData.address}
                  onChange={(e) => handleInputChange('address', e.target.value)}
                  placeholder="napr. Pribinova 40, 811 09 Bratislava"
                  className="settings-input"
                />
              </div>
            </div>
          </div>

          <div className="settings-actions">
            <button
              onClick={handleSave}
              disabled={saving}
              className="btn btn-save"
            >
              {saving ? 'Ukladám...' : '💾 Uložiť nastavenia'}
            </button>
          </div>
        </div>

        <div className="settings-section">
          <h3>Ako to funguje?</h3>
          <div className="info-box">
            <p><strong>Pri automatickej extrakcii údajov z faktúry:</strong></p>
            <ol>
              <li>Systém nájde všetky IČO, DIČ a IČ DPH v PDF dokumente</li>
              <li>Preskočí hodnoty, ktoré patria Vašej firme (odberateľovi)</li>
              <li>Použije ďalší nájdený identifikátor, ktorý patrí dodávateľovi</li>
            </ol>
            <p className="info-note">
              <strong>Príklad:</strong> Ak faktúra obsahuje IČ DPH "SK2020315440" (Vaša firma) a "SK2020309676" (dodávateľ),
              systém automaticky použije "SK2020309676" ako údaj dodávateľa.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Settings;
