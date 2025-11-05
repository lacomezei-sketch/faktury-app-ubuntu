import React from 'react';
import { exportFaktury } from '../api/client';
import './FakturyList.css';

function FakturyList({ faktury, loading, onSelectFaktura, onRefresh }) {
  const handleExport = async (faktura) => {
    try {
      const data = await exportFaktury(faktura.id);
      // Download JSON
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `faktura_${faktura.id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      alert('Chyba pri exporte: ' + (error.response?.data?.message || error.message));
    }
  };

  const getStatusBadge = (status) => {
    const statusMap = {
      'na_verifikaciu': { text: 'Na verifikáciu', class: 'status-pending' },
      'schvalena': { text: 'Schválená', class: 'status-approved' },
      'automaticky_schvalena': { text: 'Auto schválená', class: 'status-auto' },
      'odmietnuta': { text: 'Odmietnutá', class: 'status-rejected' },
    };

    const statusInfo = statusMap[status] || { text: status, class: 'status-unknown' };

    return <span className={`status-badge ${statusInfo.class}`}>{statusInfo.text}</span>;
  };

  if (loading) {
    return <div className="loading">Načítavam...</div>;
  }

  if (!faktury || faktury.length === 0) {
    return (
      <div className="empty-state">
        <p>Žiadne faktúry</p>
        <p className="empty-state-hint">Nahrajte faktúry v sekcii Upload</p>
      </div>
    );
  }

  return (
    <div className="faktury-list">
      <div className="list-header">
        <h2>Zoznam faktúr ({faktury.length})</h2>
        <button onClick={onRefresh} className="refresh-button">
          Obnoviť
        </button>
      </div>

      <table className="faktury-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Súbor</th>
            <th>Číslo faktúry</th>
            <th>Dodávateľ</th>
            <th>Suma s DPH</th>
            <th>Status</th>
            <th>Dátum</th>
            <th>Akcie</th>
          </tr>
        </thead>
        <tbody>
          {faktury.map((faktura) => (
            <tr key={faktura.id}>
              <td>{faktura.id}</td>
              <td>{faktura.file_name}</td>
              <td>{faktura.invoice_number || '-'}</td>
              <td>{faktura.supplier_name || '-'}</td>
              <td>
                {faktura.suma_s_dph
                  ? `${parseFloat(faktura.suma_s_dph).toFixed(2)} €`
                  : '-'}
              </td>
              <td>{getStatusBadge(faktura.status)}</td>
              <td>{faktura.created_at ? new Date(faktura.created_at).toLocaleString('sk') : '-'}</td>
              <td>
                <div className="action-buttons">
                  <button
                    onClick={() => onSelectFaktura(faktura)}
                    className="btn btn-edit"
                    title="Editovať"
                  >
                    Editovať
                  </button>
                  {faktura.invoice_number && (
                    <button
                      onClick={() => handleExport(faktura)}
                      className="btn btn-export"
                      title="Export JSON"
                    >
                      Export
                    </button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default FakturyList;
