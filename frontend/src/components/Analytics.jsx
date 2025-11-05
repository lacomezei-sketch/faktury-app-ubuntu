import React, { useState, useEffect } from 'react';
import { getCorrectionsAnalytics, getExtractionStats } from '../api/client';
import './Analytics.css';

function Analytics({ onBack }) {
  const [loading, setLoading] = useState(true);
  const [correctionsData, setCorrectionsData] = useState(null);
  const [extractionData, setExtractionData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadAnalytics();
  }, []);

  const loadAnalytics = async () => {
    try {
      setLoading(true);
      setError(null);

      const [corrections, extractions] = await Promise.all([
        getCorrectionsAnalytics(),
        getExtractionStats()
      ]);

      setCorrectionsData(corrections);
      setExtractionData(extractions);
    } catch (err) {
      setError('Chyba pri načítavaní analytics: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="analytics-loading">Načítavam analytics...</div>;
  }

  if (error) {
    return (
      <div className="analytics-error">
        <p>{error}</p>
        <button onClick={loadAnalytics}>Skúsiť znova</button>
      </div>
    );
  }

  const getSeverityClass = (severity) => {
    return `severity-${severity}`;
  };

  return (
    <div className="analytics-container">
      <div className="analytics-header">
        <button onClick={onBack} className="back-btn">
          ← Späť
        </button>
        <h1>Analytics Dashboard</h1>
        <button onClick={loadAnalytics} className="refresh-btn">
          🔄 Obnoviť
        </button>
      </div>

      <div className="analytics-grid">
        {/* Extraction Stats */}
        <div className="analytics-card">
          <h2>Štatistiky extrakcie</h2>
          <div className="stats-grid">
            <div className="stat-item">
              <div className="stat-value">{extractionData.total_faktury}</div>
              <div className="stat-label">Celkom faktúr</div>
            </div>
            <div className="stat-item">
              <div className="stat-value success">{extractionData.extracted}</div>
              <div className="stat-label">Extrahované</div>
            </div>
            <div className="stat-item">
              <div className="stat-value warning">{extractionData.not_extracted}</div>
              <div className="stat-label">Neextrahované</div>
            </div>
            <div className="stat-item">
              <div className="stat-value">
                {extractionData.avg_extraction_time_ms ? `${extractionData.avg_extraction_time_ms} ms` : 'N/A'}
              </div>
              <div className="stat-label">Priemerný čas</div>
            </div>
          </div>

          <h3>Metódy extrakcie</h3>
          <div className="methods-list">
            {Object.entries(extractionData.extraction_methods || {}).map(([method, count]) => (
              <div key={method} className="method-item">
                <span className="method-name">{method}</span>
                <span className="method-count">{count}x</span>
              </div>
            ))}
          </div>

          <h3>Distribúcia confidence</h3>
          <div className="confidence-bars">
            <div className="confidence-bar">
              <span className="bar-label">Vysoká (&gt; 0.8)</span>
              <div className="bar-container">
                <div
                  className="bar-fill high"
                  style={{
                    width: `${(extractionData.confidence_distribution.high / extractionData.extracted * 100)}%`
                  }}
                />
              </div>
              <span className="bar-value">{extractionData.confidence_distribution.high}</span>
            </div>
            <div className="confidence-bar">
              <span className="bar-label">Stredná (0.5 - 0.8)</span>
              <div className="bar-container">
                <div
                  className="bar-fill medium"
                  style={{
                    width: `${(extractionData.confidence_distribution.medium / extractionData.extracted * 100)}%`
                  }}
                />
              </div>
              <span className="bar-value">{extractionData.confidence_distribution.medium}</span>
            </div>
            <div className="confidence-bar">
              <span className="bar-label">Nízka (&lt; 0.5)</span>
              <div className="bar-container">
                <div
                  className="bar-fill low"
                  style={{
                    width: `${(extractionData.confidence_distribution.low / extractionData.extracted * 100)}%`
                  }}
                />
              </div>
              <span className="bar-value">{extractionData.confidence_distribution.low}</span>
            </div>
          </div>
        </div>

        {/* Corrections Analytics */}
        <div className="analytics-card">
          <h2>Analýza korektúr</h2>
          <div className="stats-grid">
            <div className="stat-item">
              <div className="stat-value error">{correctionsData.total_corrections}</div>
              <div className="stat-label">Celkom korektúr</div>
            </div>
            <div className="stat-item">
              <div className="stat-value">
                {correctionsData.avg_confidence ? correctionsData.avg_confidence.toFixed(2) : 'N/A'}
              </div>
              <div className="stat-label">Priem. confidence</div>
            </div>
          </div>

          <h3>Najproblematickejšie polia</h3>
          <div className="fields-list">
            {Object.entries(correctionsData.fields_corrected || {})
              .slice(0, 10)
              .map(([field, stats]) => (
                <div key={field} className="field-item">
                  <div className="field-info">
                    <span className="field-name">{field}</span>
                    <span className="field-percentage">{stats.percentage}%</span>
                  </div>
                  <div className="field-bar-container">
                    <div
                      className="field-bar"
                      style={{ width: `${stats.percentage}%` }}
                    />
                  </div>
                  <span className="field-count">{stats.count}x opravené</span>
                </div>
              ))}
          </div>
        </div>

        {/* Field Suggestions */}
        {Object.keys(correctionsData.field_suggestions || {}).length > 0 && (
          <div className="analytics-card full-width">
            <h2>💡 Odporúčania pre zlepšenie</h2>
            <div className="suggestions-list">
              {Object.entries(correctionsData.field_suggestions).map(([field, suggestion]) => (
                <div key={field} className={`suggestion-item ${getSeverityClass(suggestion.severity)}`}>
                  <div className="suggestion-header">
                    <span className="suggestion-field">{field}</span>
                    <span className="suggestion-badge">
                      {suggestion.severity === 'high' ? '🔴' : '🟡'} {suggestion.count}x korektúr
                    </span>
                  </div>
                  <p className="suggestion-message">{suggestion.message}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Most Corrected Invoices */}
        {correctionsData.most_corrected_faktury && correctionsData.most_corrected_faktury.length > 0 && (
          <div className="analytics-card full-width">
            <h2>Faktúry s najviac korektúrami</h2>
            <table className="corrections-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Súbor</th>
                  <th>Počet korektúr</th>
                </tr>
              </thead>
              <tbody>
                {correctionsData.most_corrected_faktury.map((faktura) => (
                  <tr key={faktura.id}>
                    <td>{faktura.id}</td>
                    <td>{faktura.file_name}</td>
                    <td className="corrections-count">{faktura.corrections_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Timeline */}
        {correctionsData.correction_timeline && correctionsData.correction_timeline.length > 0 && (
          <div className="analytics-card full-width">
            <h2>Timeline korektúr (posledných 30 dní)</h2>
            <div className="timeline-chart">
              {correctionsData.correction_timeline.slice(0, 14).reverse().map((day) => (
                <div key={day.date} className="timeline-bar">
                  <div className="timeline-date">{day.date}</div>
                  <div className="timeline-bar-container">
                    <div
                      className="timeline-bar-fill"
                      style={{
                        height: `${(day.count / Math.max(...correctionsData.correction_timeline.map(d => d.count))) * 100}%`
                      }}
                    />
                  </div>
                  <div className="timeline-count">{day.count}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default Analytics;
