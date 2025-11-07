import React, { useState, useEffect, useRef } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import { ocrRegion } from '../api/client';
import './PDFSelector.css';

// Nastavenie worker pre PDF.js - použiť lokálny worker z public priečinka
pdfjsLib.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs';

function PDFSelector({ fakturaId, fileName, activeField, onTextExtracted, onReorderPages }) {
  const canvasRef = useRef(null);
  const containerRef = useRef(null);
  const [pdf, setPdf] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [scale, setScale] = useState(1.0);
  const [loading, setLoading] = useState(true);
  const [isSelecting, setIsSelecting] = useState(false);
  const [selection, setSelection] = useState(null);
  const [extracting, setExtracting] = useState(false);
  const [rotation, setRotation] = useState(0); // 0, 90, 180, 270

  // Načítanie PDF
  useEffect(() => {
    const loadPdf = async () => {
      try {
        setLoading(true);
        // Použiť relatívnu URL - Vite proxy preusmeriuje na backend
        const url = `/api/faktury/${fakturaId}/file`;
        const loadingTask = pdfjsLib.getDocument(url);
        const pdfDoc = await loadingTask.promise;
        setPdf(pdfDoc);
        setTotalPages(pdfDoc.numPages);
        setLoading(false);
      } catch (error) {
        console.error('Chyba pri načítavaní PDF:', error);
        alert('Nepodarilo sa načítať PDF: ' + error.message);
        setLoading(false);
      }
    };

    loadPdf();
  }, [fakturaId]);

  // Renderovanie strany
  useEffect(() => {
    if (!pdf || !canvasRef.current) return;

    let renderTask = null;

    const renderPage = async () => {
      try {
        const page = await pdf.getPage(currentPage);
        const canvas = canvasRef.current;
        if (!canvas) return; // Canvas bol odmountnutý

        const context = canvas.getContext('2d');

        // Získaj rotáciu z PDF metadát (0, 90, 180, alebo 270)
        const pageRotation = page.rotate || 0;

        // Kompenzuj vnútornú rotáciu PDF - odčítaj ju od používateľskej rotácie
        // Toto zabezpečí, že PDF s 90° rotáciou sa zobrazí ako 0° pri načítaní
        const totalRotation = (rotation - pageRotation + 360) % 360;

        // Získaj viewport so škálou a kompenzovanou rotáciou
        const viewport = page.getViewport({ scale, rotation: totalRotation });

        // Zvýš rozlíšenie canvasu pre lepšiu kvalitu (backing store)
        // Používame 2x DPI pre ostrejší render a presnejšie označovanie
        const outputScale = 2;

        canvas.width = Math.floor(viewport.width * outputScale);
        canvas.height = Math.floor(viewport.height * outputScale);

        // Nastav CSS veľkosť na pôvodnú veľkosť (vizuálne)
        canvas.style.width = `${viewport.width}px`;
        canvas.style.height = `${viewport.height}px`;

        // Vyčisti canvas pred renderovaním
        context.clearRect(0, 0, canvas.width, canvas.height);

        // Škáluj kontext pre vyššie rozlíšenie
        context.save();
        context.scale(outputScale, outputScale);

        const renderContext = {
          canvasContext: context,
          viewport: viewport,
        };

        // Uložíme si render task aby sme ho mohli zrušiť
        renderTask = page.render(renderContext);
        await renderTask.promise;

        // Obnov kontext po renderovaní
        context.restore();
      } catch (error) {
        // Ignoruj chybu zrušeného renderovania
        if (error.name === 'RenderingCancelledException') {
          return;
        }
        console.error('Chyba pri renderovaní strany:', error);
      }
    };

    renderPage();

    // Cleanup funkcia - zruší renderovanie keď sa zmení závislost
    return () => {
      if (renderTask) {
        renderTask.cancel();
      }
    };
  }, [pdf, currentPage, scale, rotation]);

  // Spracovanie myši pre výber oblasti
  const handleMouseDown = (e) => {
    if (!activeField) {
      alert('Najprv vyberte pole v "Extrahované údaje", do ktorého chcete vložiť text.');
      return;
    }

    const canvas = canvasRef.current;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    setIsSelecting(true);
    setSelection({
      startX: x,
      startY: y,
      endX: x,
      endY: y,
    });
  };

  const handleMouseMove = (e) => {
    if (!isSelecting) return;

    const canvas = canvasRef.current;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    setSelection((prev) => ({
      ...prev,
      endX: x,
      endY: y,
    }));
  };

  const handleMouseUp = async (e) => {
    if (!isSelecting) return;

    setIsSelecting(false);

    const canvas = canvasRef.current;
    if (!selection || !canvas) return;

    // Vypočítaj normalizované súradnice (v percentách)
    const x = Math.min(selection.startX, selection.endX);
    const y = Math.min(selection.startY, selection.endY);
    const width = Math.abs(selection.endX - selection.startX);
    const height = Math.abs(selection.endY - selection.startY);

    // Získaj CSS rozmery (vizuálne rozmery)
    const rect = canvas.getBoundingClientRect();

    // Prevod na percentá relatívne k CSS rozmerom (nie k canvas.width/height ktoré sú 2x)
    const xPercent = (x / rect.width) * 100;
    const yPercent = (y / rect.height) * 100;
    const widthPercent = (width / rect.width) * 100;
    const heightPercent = (height / rect.height) * 100;

    // Kontrola minimálnej veľkosti výberu
    if (widthPercent < 1 || heightPercent < 1) {
      alert('Oblasť je príliš malá. Označte väčšiu oblasť.');
      setSelection(null);
      return;
    }

    try {
      setExtracting(true);

      // Volaj backend API pre OCR
      const result = await ocrRegion(fakturaId, {
        page: currentPage,
        x: xPercent,
        y: yPercent,
        width: widthPercent,
        height: heightPercent,
        field_name: activeField,
      });

      if (result.status === 'success') {
        // Odošli extrahovaný text do rodičovského komponentu
        if (onTextExtracted) {
          onTextExtracted(activeField, result.text, result);
        }
      } else {
        alert('Chyba pri extrahovaní textu: ' + result.message);
      }

      setSelection(null);
    } catch (error) {
      alert('Chyba pri OCR: ' + error.message);
    } finally {
      setExtracting(false);
    }
  };

  // Renderovanie výberu na canvas overlay
  useEffect(() => {
    if (!selection || !canvasRef.current) return;

    const canvas = canvasRef.current;
    const overlay = document.getElementById('selection-overlay');
    if (!overlay) return;

    const rect = canvas.getBoundingClientRect();
    const context = overlay.getContext('2d');

    // Nastav overlay rozmery na rovnaké ako canvas (vrátane 2x backing store)
    overlay.width = canvas.width;
    overlay.height = canvas.height;

    // Nastav CSS rozmery overlay na rovnaké ako canvas CSS rozmery
    overlay.style.width = `${rect.width}px`;
    overlay.style.height = `${rect.height}px`;

    context.clearRect(0, 0, overlay.width, overlay.height);

    // Prepočítaj selection súradnice z CSS pixelov na canvas pixely
    const outputScale = canvas.width / rect.width;
    const x = Math.min(selection.startX, selection.endX) * outputScale;
    const y = Math.min(selection.startY, selection.endY) * outputScale;
    const width = Math.abs(selection.endX - selection.startX) * outputScale;
    const height = Math.abs(selection.endY - selection.startY) * outputScale;

    // Nakreslenie obdĺžnika výberu
    context.strokeStyle = '#2196F3';
    context.lineWidth = 2 * outputScale;
    context.strokeRect(x, y, width, height);

    // Polotransparentné pozadie
    context.fillStyle = 'rgba(33, 150, 243, 0.2)';
    context.fillRect(x, y, width, height);
  }, [selection]);

  if (loading) {
    return <div className="pdf-selector-loading">Načítavam PDF...</div>;
  }

  return (
    <div className="pdf-selector" ref={containerRef}>
      <div className="pdf-toolbar">
        <div className="pdf-navigation">
          <button
            onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
            disabled={currentPage === 1}
            className="nav-btn"
          >
            ← Predošlá
          </button>
          <span className="page-info">
            Strana {currentPage} z {totalPages}
          </span>
          <button
            onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
            disabled={currentPage === totalPages}
            className="nav-btn"
          >
            Nasledujúca →
          </button>
        </div>

        <div className="pdf-controls">
          <button
            onClick={() => setRotation((r) => (r + 90) % 360)}
            className="rotate-btn"
            title="Otočiť stranu o 90°"
          >
            ↻ Otočiť
          </button>
          <button
            onClick={onReorderPages}
            className="reorder-btn"
            disabled={totalPages <= 1}
            title={totalPages <= 1 ? "Dokument má len 1 stranu" : "Upraviť poradie stránok v PDF"}
          >
            📄 Upraviť poradie stránok
          </button>
        </div>

        <div className="pdf-download">
          <a
            href={`/api/faktury/${fakturaId}/file`}
            target="_blank"
            rel="noopener noreferrer"
            className="download-link"
          >
            📥 Stiahnuť súbor
          </a>
        </div>

        <div className="pdf-zoom">
          <button onClick={() => setScale((s) => Math.max(0.5, s - 0.1))} className="zoom-btn">
            −
          </button>
          <span className="zoom-level">{Math.round(scale * 100)}%</span>
          <button onClick={() => setScale((s) => Math.min(3, s + 0.1))} className="zoom-btn">
            +
          </button>
        </div>
      </div>

      {activeField && (
        <div className="selection-hint">
          <strong>💡 Aktívne pole:</strong> {activeField}
          <br />
          Označte oblasť v PDF, z ktorej chcete extrahovať text.
        </div>
      )}

      {extracting && (
        <div className="extracting-overlay">
          <div className="extracting-message">Extrahujem text z označenej oblasti...</div>
        </div>
      )}

      <div
        className="pdf-canvas-container"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={() => {
          if (isSelecting) {
            setIsSelecting(false);
            setSelection(null);
          }
        }}
      >
        <canvas ref={canvasRef} className="pdf-canvas" />
        <canvas id="selection-overlay" className="selection-overlay" />
      </div>
    </div>
  );
}

export default PDFSelector;
