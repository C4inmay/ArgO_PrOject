import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

const toErrorMessage = (error, fallbackMessage) =>
  error?.response?.data?.detail || error?.message || fallbackMessage;

export async function fetchChatHistory() {
  try {
    const response = await api.get('/history');
    return response.data;
  } catch (error) {
    throw new Error(toErrorMessage(error, 'Unable to load chat history.'));
  }
}

export async function sendQuery(query) {
  try {
    const response = await api.post('/query', { query });
    return response.data;
  } catch (error) {
    throw new Error(toErrorMessage(error, 'Unable to process this query.'));
  }
}

export async function clearChatHistory() {
  try {
    const response = await api.post('/clear');
    return response.data;
  } catch (error) {
    throw new Error(toErrorMessage(error, 'Unable to clear chat history.'));
  }
}

export async function fetchDataSummary() {
  try {
    const response = await api.get('/data-summary');
    return response.data;
  } catch (error) {
    throw new Error(toErrorMessage(error, 'Unable to load the dataset summary.'));
  }
}

export async function fetchArgoFloats() {
  try {
    const response = await api.get('/argo-floats');
    return response.data;
  } catch (error) {
    throw new Error(toErrorMessage(error, 'Unable to load live float positions.'));
  }
}

export async function downloadDataset(filters) {
  try {
    const response = await api.post('/download', filters, { responseType: 'blob' });
    return {
      blob: response.data,
      contentType: response.headers['content-type'],
      disposition: response.headers['content-disposition'] || '',
    };
  } catch (error) {
    const detail = error?.response?.data;
    if (detail instanceof Blob) {
      const text = await detail.text();
      try {
        const parsed = JSON.parse(text);
        throw new Error(parsed.detail || 'Unable to download the requested data.');
      } catch {
        throw new Error(text || 'Unable to download the requested data.');
      }
    }
    throw new Error(toErrorMessage(error, 'Unable to download the requested data.'));
  }
}

export async function prepareDatasetDownload(filters) {
  try {
    const response = await api.post('/download/prepare', filters);
    return response.data;
  } catch (error) {
    throw new Error(toErrorMessage(error, 'Unable to prepare the requested data.'));
  }
}

export async function fetchPreparedDownload(downloadId) {
  try {
    const response = await api.get(`/download/${downloadId}`, { responseType: 'blob' });
    return {
      blob: response.data,
      contentType: response.headers['content-type'],
      disposition: response.headers['content-disposition'] || '',
    };
  } catch (error) {
    const detail = error?.response?.data;
    if (detail instanceof Blob) {
      const text = await detail.text();
      try {
        const parsed = JSON.parse(text);
        throw new Error(parsed.detail || 'Unable to download the prepared data.');
      } catch {
        throw new Error(text || 'Unable to download the prepared data.');
      }
    }
    throw new Error(toErrorMessage(error, 'Unable to download the prepared data.'));
  }
}
