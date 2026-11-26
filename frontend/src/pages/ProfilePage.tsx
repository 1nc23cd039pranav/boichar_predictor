/**
 * ProfilePage.tsx - Authenticated user account overview.
 */
import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';

const ROLE_ICONS: Record<string, string> = {
  farmer: '🌾',
  researcher: '🔬',
  admin: '⚙️',
};

export const ProfilePage: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  if (!user) return null;

  return (
    <div className="page-content">
      <Container size="sm">
        <PageHeader eyebrow="Account" title="User Profile" />

        <Card className="stack stack--6">
          <div className="profile-header">
            <div className="profile-avatar" aria-hidden="true">
              {ROLE_ICONS[user.role] || '👤'}
            </div>
            <div className="stack stack--2">
              <h2>{user.name}</h2>
              <p className="text-sm text-secondary">{user.email}</p>
              <div>
                <Badge variant="success">{user.role}</Badge>
              </div>
            </div>
          </div>

          <dl className="detail-list">
            <dt>Account ID</dt>
            <dd>#{user.id}</dd>
            <dt>Email</dt>
            <dd>{user.email}</dd>
            <dt>Role</dt>
            <dd>{user.role}</dd>
            {user.organization && (
              <>
                <dt>Organization</dt>
                <dd>{user.organization}</dd>
              </>
            )}
            {user.region && (
              <>
                <dt>Region</dt>
                <dd>{user.region}</dd>
              </>
            )}
            <dt>Member Since</dt>
            <dd>{new Date(user.created_at).toLocaleDateString()}</dd>
          </dl>

          <div className="cluster">
            <Link to="/settings" className="btn btn--outline">
              Edit Settings & Password
            </Link>
            <Button type="button" variant="danger" onClick={handleLogout}>
              Sign Out
            </Button>
          </div>
        </Card>
      </Container>
    </div>
  );
};
