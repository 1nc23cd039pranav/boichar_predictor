/**
 * LoginPage.tsx - Accessible authentication form backed by backend database records.
 */
import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/useAuth';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [email, setEmail] = useState(() => searchParams.get('email') || '');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) {
      toast.error('Please enter both email and password.');
      return;
    }
    setLoading(true);
    try {
      await login(email, password);
      toast.success('Signed in successfully.');
      navigate('/dashboard');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-card__header">
          <div className="auth-card__icon" aria-hidden="true">
            🌱
          </div>
          <h1>Welcome back</h1>
          <p className="auth-card__subtitle">Sign in to access your AgriBiochar dashboard and saved logs.</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <FormField id="email" label="Email address">
            <input
              className="field__input"
              id="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="farmer@example.com"
              required
            />
          </FormField>

          <FormField id="password" label="Password">
            <input
              className="field__input"
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </FormField>

          <Button type="submit" fullWidth loading={loading}>
            {loading ? 'Signing in…' : 'Sign in'}
          </Button>
        </form>

        <p className="auth-card__switch">
          Need an account? <Link to="/register">Create Farmer Account →</Link>
        </p>

        <div className="auth-card__divider">or continue without an account</div>

        <Link to="/analyze" className="btn btn--outline btn--full">
          Try Field Analyzer
        </Link>
      </div>
    </div>
  );
};
