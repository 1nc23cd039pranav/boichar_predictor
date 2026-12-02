/**
 * AuthContext.tsx - Persistent database-backed authentication context.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { API_BASE } from '../api/api';
import { AuthContext, type User } from './authContextDef';

const TOKEN_KEY = 'agri_token';
const USER_KEY = 'agri_user';

function readStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function readStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(readStoredToken);
  const [user, setUser] = useState<User | null>(readStoredUser);
  const loading = false;

  // Ensure legacy device-saved account records are removed from browser storage
  useEffect(() => {
    try {
      localStorage.removeItem('agri_saved_accounts');
    } catch {
      // ignore storage errors
    }
  }, []);

  const rememberUser = useCallback((nextUser: User, nextToken: string) => {
    setToken(nextToken);
    setUser(nextUser);
    try {
      localStorage.setItem(TOKEN_KEY, nextToken);
      localStorage.setItem(USER_KEY, JSON.stringify(nextUser));
    } catch {
      // ignore storage quota errors
    }
  }, []);

  // Reconcile stored session cleanly with backend on mount without discarding saved user IDs
  useEffect(() => {
    if (!token) return;
    let active = true;
    fetch(`${API_BASE}/api/auth/me`, {
      cache: 'no-store',
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (!active) return;
        if (res.ok) {
          const freshUser = (await res.json()) as User;
          rememberUser(freshUser, token);
        } else if (res.status === 401 || res.status === 403) {
          setToken(null);
          setUser(null);
          try {
            localStorage.removeItem(TOKEN_KEY);
            localStorage.removeItem(USER_KEY);
          } catch {
            // ignore
          }
        }
      })
      .catch(() => {
        // Backend sleeping / offline: preserve local cached session cleanly
      });
    return () => {
      active = false;
    };
  }, [token, rememberUser]);

  const login = useCallback(
    async (email: string, password: string) => {
      const normalizedEmail = email.trim().toLowerCase();
      const res = await fetch(`${API_BASE}/api/auth/login-json`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: normalizedEmail, password }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Login failed' }));
        throw new Error(err.detail || 'Login failed');
      }
      const data = (await res.json()) as { access_token: string; user: User };
      rememberUser(data.user, data.access_token);
    },
    [rememberUser]
  );

  const adminLogin = useCallback(async (email: string, password: string) => {
    const normalizedEmail = email.trim().toLowerCase();
    const res = await fetch(`${API_BASE}/api/admin/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: normalizedEmail, password }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Admin login failed' }));
      throw new Error(err.detail || 'Admin login failed');
    }
    const data = (await res.json()) as { access_token: string; user: User };
    setToken(data.access_token);
    setUser(data.user);
    try {
      localStorage.setItem(TOKEN_KEY, data.access_token);
      localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    } catch {
      // ignore storage errors
    }
  }, []);

  const register = useCallback(
    async (name: string, email: string, password: string, region = '', phone = '') => {
      const normalizedEmail = email.trim().toLowerCase();
      const res = await fetch(`${API_BASE}/api/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: name.trim(),
          email: normalizedEmail,
          password,
          phone: phone.trim() || null,
          region: region.trim() || null,
          role: 'farmer',
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Registration failed' }));
        throw new Error(err.detail || 'Registration failed');
      }
      const data = (await res.json()) as { access_token: string; user: User };
      rememberUser(data.user, data.access_token);
    },
    [rememberUser]
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    } catch {
      // ignore
    }
  }, []);

  const updateLocalUser = useCallback((nextUser: User) => {
    setUser(nextUser);
    try {
      localStorage.setItem(USER_KEY, JSON.stringify(nextUser));
    } catch {
      // ignore
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        login,
        adminLogin,
        register,
        logout,
        updateLocalUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
