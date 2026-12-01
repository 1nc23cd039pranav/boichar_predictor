/**
 * AuthContext.tsx - Persistent authentication + device-remembered user IDs/accounts.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { API_BASE } from '../api/api';
import { AuthContext, type SavedAccount, type User } from './authContextDef';

const TOKEN_KEY = 'agri_token';
const USER_KEY = 'agri_user';
const SAVED_ACCOUNTS_KEY = 'agri_saved_accounts';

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

function readSavedAccounts(): SavedAccount[] {
  try {
    const raw = localStorage.getItem(SAVED_ACCOUNTS_KEY);
    const parsed = raw ? (JSON.parse(raw) as SavedAccount[]) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function upsertSavedAccount(list: SavedAccount[], u: User): SavedAccount[] {
  const cleanEmail = u.email.trim().toLowerCase();
  const next: SavedAccount = {
    id: u.id,
    email: cleanEmail,
    name: u.name,
    role: u.role,
    lastUsedAt: new Date().toISOString(),
  };
  const filtered = list.filter((item) => item.email.toLowerCase() !== cleanEmail);
  return [next, ...filtered].slice(0, 8);
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(readStoredToken);
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [savedAccounts, setSavedAccounts] = useState<SavedAccount[]>(readSavedAccounts);
  const loading = false;

  const rememberUser = useCallback((nextUser: User, nextToken: string) => {
    setToken(nextToken);
    setUser(nextUser);
    try {
      localStorage.setItem(TOKEN_KEY, nextToken);
      localStorage.setItem(USER_KEY, JSON.stringify(nextUser));
    } catch {
      // ignore storage quota errors
    }
    setSavedAccounts((prev) => {
      const updated = upsertSavedAccount(prev, nextUser);
      try {
        localStorage.setItem(SAVED_ACCOUNTS_KEY, JSON.stringify(updated));
      } catch {
        // ignore storage quota errors
      }
      return updated;
    });
  }, []);

  // Reconcile stored session cleanly with backend on mount without discarding saved user IDs
  useEffect(() => {
    if (!token) return;
    let active = true;
    fetch(`${API_BASE}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (!active) return;
        if (res.ok) {
          const freshUser = (await res.json()) as User;
          rememberUser(freshUser, token);
        } else if (res.status === 401) {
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

  const register = useCallback(
    async (name: string, email: string, password: string, role = 'farmer') => {
      const normalizedEmail = email.trim().toLowerCase();
      const res = await fetch(`${API_BASE}/api/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim(), email: normalizedEmail, password, role }),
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
    setSavedAccounts((prev) => {
      const updated = upsertSavedAccount(prev, nextUser);
      try {
        localStorage.setItem(SAVED_ACCOUNTS_KEY, JSON.stringify(updated));
      } catch {
        // ignore
      }
      return updated;
    });
  }, []);

  const removeSavedAccount = useCallback((email: string) => {
    const clean = email.trim().toLowerCase();
    setSavedAccounts((prev) => {
      const updated = prev.filter((item) => item.email.toLowerCase() !== clean);
      try {
        localStorage.setItem(SAVED_ACCOUNTS_KEY, JSON.stringify(updated));
      } catch {
        // ignore
      }
      return updated;
    });
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        savedAccounts,
        login,
        register,
        logout,
        updateLocalUser,
        removeSavedAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
