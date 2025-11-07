import axios from 'axios';

// Použiť relatívnu URL - Vite proxy preusmeriuje na backend
// Alebo ak VITE_API_URL je definovaná v .env, použije sa tá
const API_URL = import.meta.env.VITE_API_URL || '/api';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Upload faktúry
export const uploadFaktury = async (files) => {
  const formData = new FormData();
  for (let file of files) {
    formData.append('files', file);
  }

  const response = await axios.post(`${API_URL}/upload`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return response.data;
};

// Získaj faktúry
export const getFaktury = async (status = 'all', limit = 10) => {
  const response = await api.get(`/faktury`, {
    params: { status, limit },
  });
  return response.data;
};

// Získaj detail faktúry
export const getFakturyDetail = async (fakturyId) => {
  const response = await api.get(`/faktury/${fakturyId}`);
  return response.data;
};

// Aktualizuj faktúru
export const updateFaktury = async (fakturyId, data) => {
  const response = await api.put(`/faktury/${fakturyId}`, data);
  return response.data;
};

// Validuj faktúru
export const validateFaktury = async (fakturyId, action, korektury = null) => {
  const response = await api.post(`/validate`, {
    faktury_id: fakturyId,
    action,
    operator: 'user@faktury-app.local', // TODO: Implementovať user authentication
    korektury,
  });
  return response.data;
};

// Export faktúry
export const exportFaktury = async (fakturyId, format = 'json') => {
  const response = await api.get(`/export`, {
    params: { faktury_id: fakturyId, format },
  });
  return response.data;
};

// Získaj partnerov
export const getPartners = async () => {
  const response = await api.get(`/partners`);
  return response.data;
};

// Analytics - Získaj analýzu korektúr
export const getCorrectionsAnalytics = async () => {
  const response = await api.get(`/analytics/corrections`);
  return response.data;
};

// Analytics - Získaj štatistiky extrakcie
export const getExtractionStats = async () => {
  const response = await api.get(`/analytics/extraction-stats`);
  return response.data;
};

// Získaj thumbnails všetkých stránok PDF
export const getFakturyPages = async (fakturyId) => {
  const response = await api.get(`/faktury/${fakturyId}/pages`);
  return response.data;
};

// Reorganizuj stránky PDF (prepíše originálny súbor)
export const reorderFakturyPages = async (fakturyId, pageOrder) => {
  const response = await api.post(`/faktury/${fakturyId}/reorder`, {
    page_order: pageOrder
  });
  return response.data;
};

// OCR konkrétnej oblasti v PDF
export const ocrRegion = async (fakturyId, regionData) => {
  const response = await api.post(`/faktury/${fakturyId}/ocr-region`, regionData);
  return response.data;
};

// Získaj uložené pozície polí pre faktúru
export const getFieldPositions = async (fakturyId) => {
  const response = await api.get(`/faktury/${fakturyId}/field-positions`);
  return response.data;
};

// Aplikuj šablónu od partnera na faktúru (automatická extrakcia)
export const applyTemplate = async (fakturyId) => {
  const response = await api.post(`/faktury/${fakturyId}/apply-template`);
  return response.data;
};

// Vyhľadaj partnerov v Oracle ERP
export const searchPartners = async (field, text) => {
  const response = await api.post(`/partners/search`, {
    field,  // 'ico', 'dic', 'ic_dph', 'name'
    text
  });
  return response.data;
};

// Získaj nastavenia vlastnej firmy
export const getCompanySettings = async () => {
  const response = await api.get(`/settings/company`);
  return response.data;
};

// Aktualizuj nastavenia vlastnej firmy
export const updateCompanySettings = async (data) => {
  const response = await api.post(`/settings/company`, data);
  return response.data;
};

export default api;
