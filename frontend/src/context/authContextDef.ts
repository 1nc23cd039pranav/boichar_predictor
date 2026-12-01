import { createContext } from 'react';

export interface User {
  id: number;
  email: string;
  name: string;
  role: string;
  organization?: string | null;
  region?: string | null;
  created_at: string;
}

export interface SavedAccount {
  id: number;
  email: string;
  name: string;
  role: string;
  lastUsedAt: string;
}

export interface AuthContextType {
  user: User | null;
  token: string | null;
  loading: boolean;
  savedAccounts: SavedAccount[];
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string, role?: string) => Promise<void>;
  logout: () => void;
  updateLocalUser: (nextUser: User) => void;
  removeSavedAccount: (email: string) => void;
}

export const AuthContext = createContext<AuthContextType | null>(null);
