import { createContext } from 'react';

export interface User {
  id: number;
  email: string;
  phone?: string | null;
  name: string;
  role: string;
  organization?: string | null;
  region?: string | null;
  preferred_crop?: string | null;
  is_active?: boolean;
  status?: string;
  created_at: string;
  updated_at?: string | null;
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
  adminLogin: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string, region?: string, phone?: string) => Promise<void>;
  logout: () => void;
  updateLocalUser: (nextUser: User) => void;
  removeSavedAccount: (email: string) => void;
}

export const AuthContext = createContext<AuthContextType | null>(null);
