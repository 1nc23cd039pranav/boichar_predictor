/**
 * SettingsPage.tsx - Account Profile & Password Update Console.
 */
import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { useTheme } from '../context/useTheme';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { FormField } from '../components/ui/FormField';

export const SettingsPage: React.FC = () => {
  const { user, token, updateLocalUser } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const [name, setName] = useState(user?.name ?? '');
  const [org, setOrg] = useState(user?.organization ?? '');
  const [region, setRegion] = useState(user?.region ?? '');
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [savingPw, setSavingPw] = useState(false);

  if (!user) return null;

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/profile`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token ?? ''}`,
        },
        body: JSON.stringify({ name, organization: org || null, region: region || null }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Failed to update profile' }));
        throw new Error(err.detail || 'Update failed');
      }
      const payload = (await res.json()) as { user: typeof user };
      updateLocalUser(payload.user);
      toast.success('Profile settings updated.');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Update failed');
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPw(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/change-password`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token ?? ''}`,
        },
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Password update failed' }));
        throw new Error(err.detail || 'Password update failed');
      }
      toast.success('Password updated cleanly.');
      setCurrentPassword('');
      setNewPassword('');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Password update failed');
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Account Settings"
          title="Profile, Organization & Security"
          description="Manage account metadata, appearance preferences, and password credentials."
        />

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <h2 className="card__title">Account Details</h2>
            <form onSubmit={handleProfileSave} className="calc-form">
              <FormField id="set-name" label="Full Name">
                <input id="set-name" className="field__input" value={name} onChange={(e) => setName(e.target.value)} required />
              </FormField>
              <FormField id="set-org" label="Organization / University">
                <input id="set-org" className="field__input" placeholder="e.g. AgriBiochar Lab" value={org} onChange={(e) => setOrg(e.target.value)} />
              </FormField>
              <FormField id="set-region" label="Agricultural Region">
                <input id="set-region" className="field__input" placeholder="e.g. Punjab / Indo-Gangetic Plain" value={region} onChange={(e) => setRegion(e.target.value)} />
              </FormField>
              <Button type="submit" loading={savingProfile}>
                {savingProfile ? 'Saving…' : 'Save Profile'}
              </Button>
            </form>

            <hr className="divider" />
            <div className="split-row">
              <div>
                <strong>Interface Theme</strong>
                <p className="text-xs text-muted">Active mode: {theme}</p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={toggleTheme}>
                Switch to {theme === 'light' ? 'Dark' : 'Light'} Mode
              </Button>
            </div>
          </Card>

          <Card className="stack stack--4">
            <h2 className="card__title">Change Password</h2>
            <form onSubmit={handlePasswordSave} className="calc-form">
              <FormField id="set-cur-pw" label="Current Password">
                <input id="set-cur-pw" type="password" className="field__input" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} required />
              </FormField>
              <FormField id="set-new-pw" label="New Password (min 6 characters)">
                <input id="set-new-pw" type="password" minLength={6} className="field__input" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
              </FormField>
              <Button type="submit" variant="outline" loading={savingPw}>
                {savingPw ? 'Updating…' : 'Update Password'}
              </Button>
            </form>
          </Card>
        </div>
      </Container>
    </div>
  );
};
