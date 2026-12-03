/**
 * Nav.tsx - Role-aware navbar + mobile drawer:
 *   - Farmers / Visitors see field analysis & agronomic modules.
 *   - On /admin or during an active Admin session, Farmer pages (Analyze, Classify,
 *     Biomass, Carbon) are hidden and replaced by a dedicated Admin header.
 */
import React, { useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Menu, Moon, Sun, LogOut, ShieldCheck, User as UserIcon } from 'lucide-react';
import { useAuth } from '../context/useAuth';
import { useTheme } from '../context/useTheme';
import { Drawer } from './ui/Drawer';
import { Button } from './ui/Button';

interface NavItem {
  to: string;
  label: string;
}

const PRIMARY_LINKS: NavItem[] = [
  { to: '/analyze', label: 'Analyze' },
  { to: '/classification', label: 'Classify' },
  { to: '/biomass', label: 'Biomass' },
  { to: '/carbon', label: 'Carbon' },
];

export const Nav: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  const isAdminRoute = location.pathname.startsWith('/admin');
  const isAdminUser = user?.role === 'admin';
  const showAdminShell = isAdminRoute || isAdminUser;

  const handleLogout = () => {
    const wasAdmin = user?.role === 'admin' || isAdminRoute;
    logout();
    setMenuOpen(false);
    navigate(wasAdmin ? '/admin' : '/');
  };

  if (showAdminShell) {
    return (
      <header>
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <nav className="navbar" aria-label="Administrator navigation">
          <div className="container navbar__inner">
            <Link to="/admin" className="navbar__brand" aria-label="AgriBiochar Admin Console">
              <span className="navbar__mark" aria-hidden="true">
                <ShieldCheck size={18} />
              </span>
              <span>
                AgriBiochar<span className="navbar__brand-muted"> Admin Portal</span>
              </span>
            </Link>

            <div className="navbar__actions">
              <button
                type="button"
                className="icon-btn"
                onClick={toggleTheme}
                aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
                title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
              >
                {theme === 'light' ? <Moon size={18} aria-hidden="true" /> : <Sun size={18} aria-hidden="true" />}
              </button>

              {isAdminUser ? (
                <div className="navbar__user-pill" title={`Single Platform Admin (${user.email})`}>
                  <ShieldCheck size={14} aria-hidden="true" />
                  <span className="navbar__user-name">Admin</span>
                  <Button type="button" variant="ghost" size="sm" onClick={handleLogout} aria-label="Sign out admin">
                    <LogOut size={15} aria-hidden="true" />
                  </Button>
                </div>
              ) : (
                <span className="text-xs text-muted">Restricted Administrator Access</span>
              )}
            </div>
          </div>
        </nav>
      </header>
    );
  }

  return (
    <header>
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>
      <nav className="navbar" aria-label="Main navigation">
        <div className="container navbar__inner">
          <Link to="/" className="navbar__brand" aria-label="AgriBiochar Intelligence home">
            <span className="navbar__mark" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 3v18M5 8c2.5-2 5-2 7 0 2-2 4.5-2 7 0M5 16c2.5-2 5-2 7 0 2-2 4.5-2 7 0" />
              </svg>
            </span>
            <span>
              AgriBiochar<span className="navbar__brand-muted"> Intelligence</span>
            </span>
          </Link>

          <div className="navbar__links">
            {PRIMARY_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => `navbar__link ${isActive ? 'navbar__link--active' : ''}`}
              >
                {item.label}
              </NavLink>
            ))}
          </div>

          <div className="navbar__actions">
            <button
              type="button"
              className="icon-btn"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
              title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
            >
              {theme === 'light' ? <Moon size={18} aria-hidden="true" /> : <Sun size={18} aria-hidden="true" />}
            </button>

            <div className="navbar__desktop-auth">
              {user ? (
                <>
                  <NavLink
                    to="/dashboard"
                    className={({ isActive }) => `navbar__link ${isActive ? 'navbar__link--active' : ''}`}
                  >
                    Dashboard
                  </NavLink>
                  <NavLink
                    to="/history"
                    className={({ isActive }) => `navbar__link ${isActive ? 'navbar__link--active' : ''}`}
                  >
                    History
                  </NavLink>
                  <NavLink
                    to="/farm-chat"
                    className={({ isActive }) => `navbar__link ${isActive ? 'navbar__link--active' : ''}`}
                  >
                    Farm Chat
                  </NavLink>
                  <div className="navbar__user-pill" title={`${user.email} (ID #${user.id})`}>
                    <span className="navbar__user-name">{(user.name || user.email || 'Farmer').trim().split(' ')[0]}</span>
                    <NavLink to="/profile" className="navbar__link" aria-label="User profile">
                      <UserIcon size={15} aria-hidden="true" />
                    </NavLink>
                    <Button type="button" variant="ghost" size="sm" onClick={handleLogout} aria-label="Log out">
                      <LogOut size={15} aria-hidden="true" />
                    </Button>
                  </div>
                </>
              ) : (
                <>
                  <NavLink to="/login" className="navbar__link">
                    Sign in
                  </NavLink>
                  <Link to="/register" className="btn btn--primary btn--sm">
                    Get started
                  </Link>
                </>
              )}
            </div>

            <button
              type="button"
              className="icon-btn navbar__hamburger"
              onClick={() => setMenuOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={menuOpen}
            >
              <Menu size={20} aria-hidden="true" />
            </button>
          </div>
        </div>
      </nav>

      <Drawer open={menuOpen} onClose={() => setMenuOpen(false)} title="Navigation">
        <div className="drawer-section-label">Core Analysis</div>
        <div className="drawer-panel__nav">
          {PRIMARY_LINKS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `drawer-link ${isActive ? 'drawer-link--active' : ''}`}
              onClick={() => setMenuOpen(false)}
            >
              {item.label}
            </NavLink>
          ))}
        </div>

        <div className="drawer-section-label">Workspace &amp; Docs</div>
        <div className="drawer-panel__nav">
          {user ? (
            <>
              <NavLink to="/dashboard" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Dashboard
              </NavLink>
              <NavLink to="/history" className="drawer-link" onClick={() => setMenuOpen(false)}>
                History
              </NavLink>
              <NavLink to="/farm-chat" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Farm Chat
              </NavLink>
              <NavLink to="/settings" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Settings
              </NavLink>
              <NavLink to="/profile" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Profile (#{user.id} · {user.name})
              </NavLink>
              <button type="button" className="drawer-link drawer-link--danger" onClick={handleLogout}>
                Sign Out
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Sign In
              </NavLink>
              <NavLink to="/register" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Create Farmer Account
              </NavLink>
            </>
          )}
          <NavLink to="/method" className="drawer-link" onClick={() => setMenuOpen(false)}>
            Methodology
          </NavLink>
        </div>
      </Drawer>
    </header>
  );
};
