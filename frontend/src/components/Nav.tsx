/**
 * Nav.tsx - Accessible sticky navbar with grouped Tools dropdown + comprehensive mobile drawer.
 */
import React, { useState, useRef, useEffect } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { Menu, Moon, Sun, LogOut, User as UserIcon, ChevronDown } from 'lucide-react';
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
  { to: '/economics', label: 'Economics' },
  { to: '/carbon', label: 'Carbon' },
  { to: '/assistant', label: 'Assistant' },
];

const TOOL_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: 'Computer Vision',
    items: [
      { to: '/classification', label: 'Residue Classifier' },
      { to: '/detection', label: 'YOLO11 Object Detector' },
      { to: '/segmentation', label: 'Mask Segmentation' },
    ],
  },
  {
    title: 'ML & Process Engineering',
    items: [
      { to: '/predictor', label: 'Biochar Yield Predictor' },
      { to: '/simulator', label: 'Virtual Pyrolysis Simulator' },
      { to: '/optimizer', label: 'Optuna Optimizer' },
      { to: '/quality', label: 'Biochar Quality & Lab Ledger' },
    ],
  },
  {
    title: 'Geospatial, Reports & Research',
    items: [
      { to: '/map', label: 'Regional Residue Map' },
      { to: '/reports', label: 'Reports & CSV Export' },
      { to: '/admin', label: 'Research & Admin Telemetry' },
    ],
  },
];

export const Nav: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setToolsOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const handleLogout = () => {
    logout();
    setMenuOpen(false);
    navigate('/');
  };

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

            <div className="nav-dropdown" ref={dropdownRef}>
              <button
                type="button"
                className="navbar__link"
                aria-expanded={toolsOpen}
                onClick={() => setToolsOpen((o) => !o)}
              >
                Modules <ChevronDown size={14} aria-hidden="true" />
              </button>
              {toolsOpen && (
                <div className="nav-dropdown__menu" role="menu">
                  {TOOL_GROUPS.map((group) => (
                    <div key={group.title}>
                      <div className="nav-dropdown__group">{group.title}</div>
                      {group.items.map((sub) => (
                        <NavLink
                          key={sub.to}
                          to={sub.to}
                          onClick={() => setToolsOpen(false)}
                          className={({ isActive }) =>
                            `nav-dropdown__item ${isActive ? 'nav-dropdown__item--active' : ''}`
                          }
                        >
                          {sub.label}
                        </NavLink>
                      ))}
                    </div>
                  ))}
                </div>
              )}
            </div>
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
                  <div className="navbar__user-pill" title={user.email}>
                    <span className="navbar__user-name">{user.name.split(' ')[0]}</span>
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

        {TOOL_GROUPS.map((grp) => (
          <div key={grp.title}>
            <hr className="divider" />
            <div className="drawer-section-label">{grp.title}</div>
            <div className="drawer-panel__nav">
              {grp.items.map((item) => (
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
          </div>
        ))}

        <hr className="divider" />
        <div className="drawer-section-label">Workspace & Docs</div>
        <div className="drawer-panel__nav">
          {user ? (
            <>
              <NavLink to="/dashboard" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Dashboard
              </NavLink>
              <NavLink to="/history" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Analysis History
              </NavLink>
              <NavLink to="/settings" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Settings
              </NavLink>
              <NavLink to="/profile" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Profile ({user.name})
              </NavLink>
              <button type="button" className="drawer-link drawer-link--danger" onClick={handleLogout}>
                Sign out
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Sign in
              </NavLink>
              <NavLink to="/register" className="drawer-link" onClick={() => setMenuOpen(false)}>
                Create account
              </NavLink>
            </>
          )}
          <NavLink to="/method" className="drawer-link" onClick={() => setMenuOpen(false)}>
            Methodology
          </NavLink>
          <NavLink to="/accuracy" className="drawer-link" onClick={() => setMenuOpen(false)}>
            Accuracy & Limits
          </NavLink>
        </div>
      </Drawer>
    </header>
  );
};
