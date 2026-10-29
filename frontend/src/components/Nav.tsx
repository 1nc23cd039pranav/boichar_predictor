import React from 'react';

export const Nav: React.FC = () => {
  return (
    <nav className="nav" aria-label="Main navigation">
      <div className="container nav__inner">
        <a href="#main-content" className="nav__brand" aria-label="Biochar field analysis">
          <span className="nav__mark" aria-hidden="true">B</span>
          <span>Biochar field analysis</span>
        </a>
        <div className="nav__status">
          <span className="nav__status-dot" aria-hidden="true" />
          <span>Decision support</span>
        </div>
      </div>
    </nav>
  );
};
