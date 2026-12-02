/**
 * RegisterPage.tsx - Farmer-only account registration form with Region field.
 */
import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../context/useAuth';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';

const REGION_SUGGESTIONS = [
  'Andhra Pradesh',
  'Bihar',
  'Gujarat',
  'Haryana',
  'Karnataka',
  'Madhya Pradesh',
  'Maharashtra',
  'Odisha',
  'Punjab',
  'Rajasthan',
  'Tamil Nadu',
  'Telangana',
  'Uttar Pradesh',
  'West Bengal',
];

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [region, setRegion] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !email.trim() || !region.trim() || !password) {
      toast.error('Please fill all required fields including your region.');
      return;
    }
    if (password.length < 6) {
      toast.error('Password must be at least 6 characters.');
      return;
    }
    setLoading(true);
    try {
      await register(name, email, password, region, phone);
      toast.success('Farmer account created.');
      navigate('/dashboard');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Registration failed';
      if (msg.toLowerCase().includes('already exists') || msg.toLowerCase().includes('already registered')) {
        toast.error('An account with this email already exists. Please log in.');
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
      <div className="auth-card">
        <div className="auth-card__header">
          <div className="auth-card__icon" aria-hidden="true">
            🌾
          </div>
          <h1>Create Farmer Account</h1>
          <p className="auth-card__subtitle">
            Register as a Farmer to analyze fields, save logs, and plan biochar application.
          </p>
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
              placeholder="farmer@example.com"
              required
            />
          </FormField>

          <FormField id="reg-phone" label="Phone number (optional)">
            <input
              className="field__input"
              id="reg-phone"
              type="tel"
              autoComplete="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+91 98765 43210"
            />
          </FormField>

          <FormField id="reg-region" label="Region / State" hint="Choose or type your agricultural state or district">
            <input
              className="field__input"
              id="reg-region"
              type="text"
              list="farmer-region-options"
              autoComplete="address-level1"
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              placeholder="e.g. Karnataka, Punjab, Maharashtra"
              required
            />
            <datalist id="farmer-region-options">
              {REGION_SUGGESTIONS.map((r) => (
                <option key={r} value={r} />
              ))}
            </datalist>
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

          <div
            className="role-card role-card--active"
            style={{ pointerEvents: 'none' }}
            aria-label="Account role: Farmer"
          >
            <span className="role-card__label">🌾 Farmer Account</span>
            <span className="role-card__desc">
              Field biomass &amp; residue analysis, live camera upload, and biochar advisory
            </span>
          </div>

          <Button type="submit" fullWidth loading={loading}>
            {loading ? 'Creating farmer account…' : 'Create Farmer Account'}
          </Button>
        </form>

        <p className="auth-card__switch">
          Already have an account? <Link to="/login">Sign in →</Link>
        </p>
      </div>
    </div>
  );
};
