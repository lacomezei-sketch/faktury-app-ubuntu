import React, { useState, useEffect } from 'react';
import UploadSection from './components/UploadSection';
import ValidationPanel from './components/ValidationPanel';
import FakturyList from './components/FakturyList';
import Analytics from './components/Analytics';
import Settings from './components/Settings';
import { getFaktury } from './api/client';
import './App.css';

function App() {
  const [selectedFaktura, setSelectedFaktura] = useState(null);
  const [faktury, setFaktury] = useState([]);
  const [loading, setLoading] = useState(false);
  const [view, setView] = useState('upload'); // 'upload' | 'validation' | 'list' | 'analytics' | 'settings'

  const loadFaktury = async () => {
    try {
      setLoading(true);
      const data = await getFaktury('all', 100);
      setFaktury(data.faktury || []);
    } catch (error) {
      console.error('Chyba pri načítavaní faktúr:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFaktury();
  }, []);

  const handleUploadSuccess = () => {
    loadFaktury();
    setView('list');
  };

  const handleSelectFaktura = (faktura) => {
    setSelectedFaktura(faktura);
    setView('validation');
  };

  const handleValidationComplete = () => {
    loadFaktury();
    setSelectedFaktura(null);
    setView('list');
  };

  return (
    <div className="app">
      <header className="app-header">
        <h1>Extrahovanie údajov z faktúr</h1>
        <nav className="app-nav">
          <button
            className={view === 'upload' ? 'active' : ''}
            onClick={() => setView('upload')}
          >
            Upload
          </button>
          <button
            className={view === 'list' ? 'active' : ''}
            onClick={() => setView('list')}
          >
            Zoznam faktúr
          </button>
          <button
            className={view === 'analytics' ? 'active' : ''}
            onClick={() => setView('analytics')}
          >
            📊 Analytics
          </button>
          <button
            className={view === 'settings' ? 'active' : ''}
            onClick={() => setView('settings')}
          >
            ⚙️ Nastavenia
          </button>
        </nav>
      </header>

      <main className="app-main">
        {view === 'upload' && (
          <UploadSection onUploadSuccess={handleUploadSuccess} />
        )}

        {view === 'list' && (
          <FakturyList
            faktury={faktury}
            loading={loading}
            onSelectFaktura={handleSelectFaktura}
            onRefresh={loadFaktury}
          />
        )}

        {view === 'validation' && selectedFaktura && (
          <ValidationPanel
            faktura={selectedFaktura}
            onComplete={handleValidationComplete}
            onBack={() => {
              loadFaktury();
              setView('list');
            }}
          />
        )}

        {view === 'analytics' && (
          <Analytics onBack={() => setView('list')} />
        )}

        {view === 'settings' && (
          <Settings onBack={() => setView('list')} />
        )}
      </main>
    </div>
  );
}

export default App;
