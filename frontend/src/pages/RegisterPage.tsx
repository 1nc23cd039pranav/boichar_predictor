/**
 * RegisterPage.tsx - Account registration with accessible role selection.
 */
import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/useAuth';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';

const ROLES = [
  { value: 'farmer', label: 'Farmer', desc: 'Field biomass & rotation planning' },
  { value: 'researcher', label: 'Researcher', desc: 'Agronomic & model inspection' },
  { value: 'admin', label: 'Admin', desc: 'Platform review access' },
];

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('farmer');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !email || !password) {
      toast.error('Please fill all fields.');
      return;
    }
    if (password.length < 6) {
      toast.error('Password must be at least 6 characters.');
      return;
    }
    setLoading(true);
    try {
      await register(name, email, password, role);
      toast.success('Account created.');
      navigate('/dashboard');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Registration failed';
      if (msg.toLowerCase().includes('already registered')) {
        toast.error('Account already exists. Redirecting to Sign in…');
        navigate(`/login?email=${encodeURIComponent(email.trim().toLowerCase())}`);
      } else {
        toast.error(msg);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card auth-card--wide">
        <div className="auth-card__header">
          <div className="auth-card__icon" aria-hidden="true">
            🌱
          </div>
          <h1>Create account</h1>
          <p className="auth-card__subtitle">Register for AgriBiochar Intelligence</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <FormField id="name" label="Full name">
            <input
              className="field__input"
              id="name"
              type="text"
              autoComplete="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Asha Kulkarni"
              required
            />
          </FormField>

          <FormField id="reg-email" label="Email address">
            <input
              className="field__input"
              id="reg-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              required
            />
          </FormField>

          <FormField id="reg-password" label="Password" hint="Minimum 6 characters">
            <input
              className="field__input"
              id="reg-password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </FormField>

          <div className="field">
            <span className="field__label">Select role</span>
            <div className="role-cards" role="radiogroup" aria-label="Account role">
              {ROLES.map((r) => (
                <label
                  key={r.value}
                  className={`role-card ${role === r.value ? 'role-card--active' : ''}`}
                >
                  <input
                    type="radio"
                    name="role"
                    value={r.value}
                    checked={role === r.value}
                    onChange={() => setRole(r.value)}
                    className="sr-only"
                  />
                  <span className="role-card__label">{r.label}</span>
                  <span className="role-card__desc">{r.desc}</span>
                </label>
              ))}
            </div>
          </div>

          <Button type="submit" fullWidth loading={loading}>
            {loading ? 'Creating account…' : 'Create account'}
          </Button>
        </form>

        <p className="auth-card__switch">
          Already have an account? <Link to="/login">Sign in →</Link>
        </p>
      </div>
    </div>
  );
};
