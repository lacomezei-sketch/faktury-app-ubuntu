import React, { useState, useMemo } from 'react';
import { exportFaktury } from '../api/client';
import './FakturyList.css';

function FakturyList({ faktury, loading, onSelectFaktura, onRefresh }) {
  const [activeFilter, setActiveFilter] = useState('all');
  const [sortColumn, setSortColumn] = useState('created_at');
  const [sortDirection, setSortDirection] = useState('desc');

  const handleSort = (column) => {
    if (sortColumn === column) {
      // Prepni smer zoradenia
      setSortDirection(sortDirection === 'asc' ? 'desc' : 'asc');
    } else {
      // Nový stĺpec, defaultne zostupne
      setSortColumn(column);
      setSortDirection('desc');
    }
  };

  const getSortIcon = (column) => {
    if (sortColumn !== column) {
      return <span className="sort-icon">⇅</span>;
    }
    return sortDirection === 'asc' ? <span className="sort-icon active">↑</span> : <span className="sort-icon active">↓</span>;
  };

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

  // Vypočítaj počty faktúr podľa statusu
  const statusCounts = useMemo(() => {
    if (!faktury) return { all: 0, na_verifikaciu: 0, schvalena: 0, odmietnuta: 0 };

    return {
      all: faktury.length,
      na_verifikaciu: faktury.filter(f => f.status === 'na_verifikaciu').length,
      schvalena: faktury.filter(f => f.status === 'schvalena' || f.status === 'automaticky_schvalena').length,
      odmietnuta: faktury.filter(f => f.status === 'odmietnuta').length,
    };
  }, [faktury]);

  // Filtruj a zoradi faktúry
  const filteredFaktury = useMemo(() => {
    if (!faktury) return [];

    let filtered = faktury;

    // Aplikuj filter podľa statusu
    if (activeFilter === 'na_verifikaciu') {
      filtered = faktury.filter(f => f.status === 'na_verifikaciu');
    } else if (activeFilter === 'schvalena') {
      filtered = faktury.filter(f => f.status === 'schvalena' || f.status === 'automaticky_schvalena');
    } else if (activeFilter === 'odmietnuta') {
      filtered = faktury.filter(f => f.status === 'odmietnuta');
    }

    // Zoradi podľa vybraného stĺpca
    return [...filtered].sort((a, b) => {
      let aValue = a[sortColumn];
      let bValue = b[sortColumn];

      // Spracuj rôzne typy hodnôt
      if (sortColumn === 'created_at') {
        aValue = new Date(aValue);
        bValue = new Date(bValue);
      } else if (sortColumn === 'suma_s_dph') {
        aValue = parseFloat(aValue) || 0;
        bValue = parseFloat(bValue) || 0;
      } else if (sortColumn === 'id') {
        aValue = parseInt(aValue) || 0;
        bValue = parseInt(bValue) || 0;
      } else {
        // Pre textové hodnoty (názov, status, atď.)
        aValue = (aValue || '').toString().toLowerCase();
        bValue = (bValue || '').toString().toLowerCase();
      }

      // Porovnaj hodnoty
      if (aValue < bValue) return sortDirection === 'asc' ? -1 : 1;
      if (aValue > bValue) return sortDirection === 'asc' ? 1 : -1;
      return 0;
    });
  }, [faktury, activeFilter, sortColumn, sortDirection]);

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
        <h2>Zoznam faktúr ({filteredFaktury.length})</h2>
        <button onClick={onRefresh} className="refresh-button">
          Obnoviť
        </button>
      </div>

      {/* Filter tabs */}
      <div className="status-filters">
        <button
          className={`filter-tab ${activeFilter === 'all' ? 'active' : ''}`}
          onClick={() => setActiveFilter('all')}
        >
          Všetky <span className="count">{statusCounts.all}</span>
        </button>
        <button
          className={`filter-tab ${activeFilter === 'na_verifikaciu' ? 'active' : ''}`}
          onClick={() => setActiveFilter('na_verifikaciu')}
        >
          Na overenie <span className="count">{statusCounts.na_verifikaciu}</span>
        </button>
        <button
          className={`filter-tab ${activeFilter === 'schvalena' ? 'active' : ''}`}
          onClick={() => setActiveFilter('schvalena')}
        >
          Schválené <span className="count">{statusCounts.schvalena}</span>
        </button>
        <button
          className={`filter-tab ${activeFilter === 'odmietnuta' ? 'active' : ''}`}
          onClick={() => setActiveFilter('odmietnuta')}
        >
          Odmietnuté <span className="count">{statusCounts.odmietnuta}</span>
        </button>
      </div>

      {filteredFaktury.length === 0 ? (
        <div className="empty-state">
          <p>Žiadne faktúry v tejto kategórii</p>
          <p className="empty-state-hint">Skúste zmeniť filter alebo nahrať nové faktúry</p>
        </div>
      ) : (
        <table className="faktury-table">
        <thead>
          <tr>
            <th className="sortable" onClick={() => handleSort('id')}>
              ID {getSortIcon('id')}
            </th>
            <th className="sortable" onClick={() => handleSort('file_name')}>
              Súbor {getSortIcon('file_name')}
            </th>
            <th className="sortable" onClick={() => handleSort('invoice_number')}>
              Číslo faktúry {getSortIcon('invoice_number')}
            </th>
            <th className="sortable" onClick={() => handleSort('supplier_name')}>
              Dodávateľ {getSortIcon('supplier_name')}
            </th>
            <th className="sortable" onClick={() => handleSort('suma_s_dph')}>
              Suma s DPH {getSortIcon('suma_s_dph')}
            </th>
            <th className="sortable" onClick={() => handleSort('status')}>
              Status {getSortIcon('status')}
            </th>
            <th className="sortable" onClick={() => handleSort('created_at')}>
              Dátum {getSortIcon('created_at')}
            </th>
            <th>Akcie</th>
          </tr>
        </thead>
        <tbody>
          {filteredFaktury.map((faktura) => (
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
      )}
    </div>
  );
}

export default FakturyList;
