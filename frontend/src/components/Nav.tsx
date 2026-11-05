import React from 'react';
import { Badge } from './ui/Badge';

export const Nav: React.FC = () => {
  return (
    <nav className="nav" aria-label="Main navigation">
      <div className="container nav__inner">
        <a href="#main-content" className="nav__brand" aria-label="Biochar field analysis">
          <span className="nav__mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M12 3v18M5 8c2.5-2 5-2 7 0 2-2 4.5-2 7 0M5 16c2.5-2 5-2 7 0 2-2 4.5-2 7 0" />
            </svg>
          </span>
          <span>Biochar<span className="nav__brand-muted"> / field analysis</span></span>
        </a>
        <div className="nav__status">
          <span className="nav__status-dot" aria-hidden="true" />
          <Badge variant="success">Decision support</Badge>
        </div>
      </div>
    </nav>
  );
};
