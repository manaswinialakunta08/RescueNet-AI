import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { checkBackendHealth } from '../services/api';
import type {
  BackendApiStatus,
  ChatMessage,
  LocationAnalysisResult,
  SelectedLocation,
} from '../types/api';

interface RescueNetContextValue {
  selectedLocation: SelectedLocation | null;
  setSelectedLocation: (loc: SelectedLocation | null) => void;
  analysisResult: LocationAnalysisResult | null;
  setAnalysisResult: (res: LocationAnalysisResult | null) => void;
  chatMessages: ChatMessage[];
  addChatMessage: (msg: ChatMessage) => void;
  clearChat: () => void;
  apiStatus: BackendApiStatus | null;
  refreshApiStatus: () => Promise<void>;
}

const LEGACY_LOCATION_STORAGE_KEY = 'rescuenet_selected_location_v1';

const RescueNetContext = createContext<RescueNetContextValue | undefined>(undefined);

const INITIAL_CHAT: ChatMessage[] = [];

function clearTemporaryBrowserStorage(): void {
  try {
    window.sessionStorage.removeItem(LEGACY_LOCATION_STORAGE_KEY);
    window.localStorage.removeItem(LEGACY_LOCATION_STORAGE_KEY);
  } catch {
    // Ignore storage errors cleanly
  }
}

export const RescueNetProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Always start fresh on a full page load / browser refresh; keep session state in memory only
  const [selectedLocation, setSelectedLocationState] = useState<SelectedLocation | null>(() => {
    clearTemporaryBrowserStorage();
    return null;
  });
  const [analysisResult, setAnalysisResult] = useState<LocationAnalysisResult | null>(null);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>(INITIAL_CHAT);
  const [apiStatus, setApiStatus] = useState<BackendApiStatus | null>(null);

  const setSelectedLocation = useCallback((loc: SelectedLocation | null) => {
    setSelectedLocationState(loc);
    // Clear previous analysis immediately so switching locations within the session always refreshes
    setAnalysisResult(null);
  }, []);

  const refreshApiStatus = async () => {
    const status = await checkBackendHealth();
    setApiStatus(status);
  };

  useEffect(() => {
    void refreshApiStatus();
  }, []);

  const addChatMessage = (msg: ChatMessage) => {
    setChatMessages((prev) => [...prev, msg]);
  };

  const clearChat = () => {
    setChatMessages(INITIAL_CHAT);
  };

  return (
    <RescueNetContext.Provider
      value={{
        selectedLocation,
        setSelectedLocation,
        analysisResult,
        setAnalysisResult,
        chatMessages,
        addChatMessage,
        clearChat,
        apiStatus,
        refreshApiStatus,
      }}
    >
      {children}
    </RescueNetContext.Provider>
  );
};

export function useRescueNet(): RescueNetContextValue {
  const ctx = useContext(RescueNetContext);
  if (!ctx) {
    throw new Error('useRescueNet must be used within RescueNetProvider');
  }
  return ctx;
}
