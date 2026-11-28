import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiClient, ApiError } from '../api/client';
import type { CategoryView, StudentView } from '../types/api';

interface AuthContextValue {
  user: StudentView | null;
  categories: CategoryView[];
  loading: boolean;
  refreshUser: () => Promise<void>;
  login: (studentNo: string, password: string) => Promise<StudentView>;
  register: (studentNo: string, name: string, password: string) => Promise<StudentView>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<StudentView | null>(null);
  const [categories, setCategories] = useState<CategoryView[]>([]);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    try {
      const me = await apiClient.getMe();
      setUser(me);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setUser(null);
      } else {
        setUser(null);
      }
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [catsResult, meResult] = await Promise.allSettled([
          apiClient.getCategories(),
          apiClient.getMe(),
        ]);
        if (!active) return;
        if (catsResult.status === 'fulfilled') {
          setCategories(catsResult.value);
        }
        if (meResult.status === 'fulfilled') {
          setUser(meResult.value);
        } else {
          setUser(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (studentNo: string, password: string) => {
    const me = await apiClient.login({ studentNo, password });
    setUser(me);
    return me;
  }, []);

  const register = useCallback(async (studentNo: string, name: string, password: string) => {
    return apiClient.register({ studentNo, name, password });
  }, []);

  const logout = useCallback(async () => {
    await apiClient.logout();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, categories, loading, refreshUser, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth 必须在 AuthProvider 内使用');
  return ctx;
}
