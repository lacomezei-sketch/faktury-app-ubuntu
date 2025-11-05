import React, { useState, useEffect } from 'react';
import { getFakturyPages, reorderFakturyPages } from '../api/client';
import './PageReorder.css';

function PageReorder({ fakturaId, onReordered, onClose }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [pages, setPages] = useState([]);
  const [draggedIndex, setDraggedIndex] = useState(null);
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    loadPages();
  }, [fakturaId]);

  const loadPages = async () => {
    try {
      setLoading(true);
      const data = await getFakturyPages(fakturaId);
      setPages(data.pages);
      setHasChanges(false);
    } catch (error) {
      alert('Chyba pri načítavaní stránok: ' + error.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDragStart = (e, index) => {
    setDraggedIndex(index);
    e.dataTransfer.effectAllowed = 'move';
  };

  const handleDragOver = (e, index) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
  };

  const handleDrop = (e, dropIndex) => {
    e.preventDefault();

    if (draggedIndex === null || draggedIndex === dropIndex) {
      return;
    }

    const newPages = [...pages];
    const draggedPage = newPages[draggedIndex];

    // Remove from old position
    newPages.splice(draggedIndex, 1);

    // Insert at new position
    newPages.splice(dropIndex, 0, draggedPage);

    setPages(newPages);
    setDraggedIndex(null);
    setHasChanges(true);
  };

  const handleDragEnd = () => {
    setDraggedIndex(null);
  };

  const handleSave = async () => {
    if (!hasChanges) {
      alert('Neboli vykonané žiadne zmeny');
      return;
    }

    if (!confirm('Naozaj chcete prepísať PDF s novým poradím stránok? Vytvorí sa záloha originálneho súboru.')) {
      return;
    }

    try {
      setSaving(true);

      // Extract page numbers in new order
      const pageOrder = pages.map(p => p.page_number);

      await reorderFakturyPages(fakturaId, pageOrder);

      alert('PDF bolo reorganizované. Záloha originálneho súboru bola vytvorená.');
      setHasChanges(false);

      if (onReordered) {
        onReordered();
      }
    } catch (error) {
      alert('Chyba pri reorganizácii: ' + error.message);
    } finally {
      setSaving(false);
    }
  };

  const handleReset = () => {
    loadPages();
  };

  if (loading) {
    return (
      <div className="page-reorder-modal">
        <div className="modal-content">
          <div className="loading">Načítavam stránky...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-reorder-modal" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Reorganizácia stránok PDF</h3>
          <button onClick={onClose} className="close-btn">✕</button>
        </div>

        <div className="modal-body">
          <div className="instructions">
            <p><strong>Inštrukcie:</strong> Presuňte stránky myšou do požadovaného poradia.</p>
            {hasChanges && (
              <p className="changes-notice">⚠️ Boli vykonané zmeny. Nezabudnite uložiť!</p>
            )}
          </div>

          <div className="pages-container">
            {pages.map((page, index) => (
              <div
                key={page.page_number}
                className={`page-item ${draggedIndex === index ? 'dragging' : ''}`}
                draggable
                onDragStart={(e) => handleDragStart(e, index)}
                onDragOver={(e) => handleDragOver(e, index)}
                onDrop={(e) => handleDrop(e, index)}
                onDragEnd={handleDragEnd}
              >
                <div className="page-number">#{index + 1}</div>
                <img
                  src={page.thumbnail}
                  alt={`Strana ${page.page_number}`}
                  className="page-thumbnail"
                />
                <div className="original-number">Originál: {page.page_number}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="modal-footer">
          <button
            onClick={handleReset}
            className="btn btn-secondary"
            disabled={saving || !hasChanges}
          >
            Resetovať
          </button>
          <button
            onClick={handleSave}
            className="btn btn-primary"
            disabled={saving || !hasChanges}
          >
            {saving ? 'Ukladám...' : 'Uložiť poradie'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default PageReorder;
