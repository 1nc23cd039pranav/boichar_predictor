/**
 * AuthContext.tsx - Authentication state management.
 * Preserves existing /api/auth endpoints and localStorage persistence.
 */
import React, { useCallback, useState } from 'react';
import { API_BASE } from '../api/api';
import { AuthContext, type User } from './authContextDef';

function readStoredToken(): string | null {
  try {
    return localStorage.getItem('agri_token');
  } catch {
    return null;
  }
}

function readStoredUser(): User | null {
  try {
    const raw = localStorage.getItem('agri_user');
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(readStoredToken);
  const [user, setUser] = useState<User | null>(readStoredUser);
  const loading = false;

  const login = useCallback(async (email: string, password: string) => {
    const res = await fetch(`${API_BASE}/api/auth/login-json`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Login failed' }));
      throw new Error(err.detail || 'Login failed');
    }
    const data = await res.json();
    setToken(data.access_token);
    setUser(data.user);
    localStorage.setItem('agri_token', data.access_token);
    localStorage.setItem('agri_user', JSON.stringify(data.user));
  }, []);

  const register = useCallback(async (name: string, email: string, password: string, role = 'farmer') => {
    const res = await fetch(`${API_BASE}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password, role }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Registration failed' }));
      throw new Error(err.detail || 'Registration failed');
    }
    const data = await res.json();
    setToken(data.access_token);
    setUser(data.user);
    localStorage.setItem('agri_token', data.access_token);
    localStorage.setItem('agri_user', JSON.stringify(data.user));
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    localStorage.removeItem('agri_token');
    localStorage.removeItem('agri_user');
  }, []);

  const updateLocalUser = useCallback((nextUser: User) => {
    setUser(nextUser);
    localStorage.setItem('agri_user', JSON.stringify(nextUser));
  }, []);

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout, updateLocalUser }}>
      {children}
    </AuthContext.Provider>
  );
}
