import React, { useState } from 'react';
import { uploadFaktury } from '../api/client';
import './UploadSection.css';

function UploadSection({ onUploadSuccess }) {
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles(selectedFiles);
    setError(null);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const droppedFiles = Array.from(e.dataTransfer.files);
    setFiles(droppedFiles);
    setError(null);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  const handleUpload = async () => {
    if (files.length === 0) {
      setError('Vyberte súbory na nahratie');
      return;
    }

    try {
      setUploading(true);
      setError(null);
      const result = await uploadFaktury(files);

      // Success
      setFiles([]);
      if (onUploadSuccess) {
        onUploadSuccess(result);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Chyba pri nahrávaní súborov');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="upload-section">
      <h2>Nahrať faktúru</h2>

      <div
        className="drop-zone"
        onDrop={handleDrop}
        onDragOver={handleDragOver}
      >
        <input
          type="file"
          id="file-input"
          multiple
          accept=".pdf,.jpg,.jpeg,.png,.tiff,.bmp"
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />

        <label htmlFor="file-input" className="drop-zone-label">
          <div className="drop-zone-icon">📁</div>
          <p>Pretiahnite súbory sem alebo kliknite pre výber</p>
          <p className="drop-zone-hint">Podporované formáty: PDF, JPEG, PNG, TIFF, BMP</p>
        </label>
      </div>

      {files.length > 0 && (
        <div className="file-list">
          <h3>Vybrané súbory ({files.length}):</h3>
          <ul>
            {files.map((file, index) => (
              <li key={index}>
                {file.name} ({(file.size / 1024).toFixed(2)} KB)
              </li>
            ))}
          </ul>
        </div>
      )}

      {error && (
        <div className="error-message">{error}</div>
      )}

      <button
        className="upload-button"
        onClick={handleUpload}
        disabled={uploading || files.length === 0}
      >
        {uploading ? 'Nahrávam...' : 'Nahrať faktúru'}
      </button>
    </div>
  );
}

export default UploadSection;
