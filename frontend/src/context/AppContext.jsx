import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../services/api';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [datasets, setDatasets] = useState([]);
  const [activeDatasetId, setActiveDatasetId] = useState(() => {
    try { return localStorage.getItem('vox-active-dataset') || ''; } catch { return ''; }
  });
  const [datasetsLoading, setDatasetsLoading] = useState(true);
  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState('');

  const activeDataset = useMemo(
    () => datasets.find((d) => d.id === activeDatasetId) || null,
    [datasets, activeDatasetId]
  );

  const refreshDatasets = useCallback(async () => {
    setDatasetsLoading(true);
    try {
      const data = await api.listDatasets();
      const list = data.datasets || [];
      setDatasets(list);
      setActiveDatasetId((prev) => {
        if (prev && list.some((d) => d.id === prev)) return prev;
        return list[0]?.id || '';
      });
    } catch (e) {
      setError(e.message);
    } finally {
      setDatasetsLoading(false);
    }
  }, []);

  const refreshHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const data = await api.getHistory(50);
      setHistory(data.history || []);
    } catch (e) {
      console.error(e);
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  const refreshSettings = useCallback(async () => {
    try {
      const data = await api.settings();
      setSettings(data);
    } catch (e) {
      console.error(e);
    }
  }, []);

  useEffect(() => {
    refreshDatasets();
    refreshHistory();
    refreshSettings();
  }, [refreshDatasets, refreshHistory, refreshSettings]);

  useEffect(() => {
    try {
      if (activeDatasetId) localStorage.setItem('vox-active-dataset', activeDatasetId);
      else localStorage.removeItem('vox-active-dataset');
    } catch {}
  }, [activeDatasetId]);

  const selectDataset = (id) => setActiveDatasetId(id);

  const removeDataset = async (id) => {
    await api.deleteDataset(id);
    if (activeDatasetId === id) setActiveDatasetId('');
    await refreshDatasets();
    await refreshHistory();
  };

  const value = {
    datasets, datasetsLoading, refreshDatasets,
    activeDatasetId, activeDataset, selectDataset, removeDataset,
    history, historyLoading, refreshHistory,
    settings, refreshSettings,
    error, setError,
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used within AppProvider');
  return ctx;
}
