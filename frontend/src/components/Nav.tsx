/**
 * Nav.tsx - Navigation bar with links to all pages.
 */
import React from 'react';

interface NavProps {
  currentPage: string;
  onNavigate: (page: string) => void;
}

export const Nav: React.FC<NavProps> = ({ currentPage, onNavigate }) => {
  const links = [
    { id: 'analyze', label: 'Analyse' },
    { id: 'method',  label: 'Method' },
    { id: 'accuracy', label: 'Accuracy' },
    { id: 'terms',   label: 'Terms' },
    { id: 'privacy', label: 'Privacy' },
  ];

  return (
    <nav className="nav" aria-label="Main navigation">
      <div className="container nav__inner">
        <a
          href="#"
          className="nav__brand"
          onClick={e => { e.preventDefault(); onNavigate('analyze'); }}
          aria-label="Agri-Residue Biochar Platform — home"
        >
          Biochar Platform
        </a>
        <ul className="nav__links" role="list">
          {links.map(({ id, label }) => (
            <li key={id}>
              <a
                href="#"
                className={currentPage === id ? 'active' : ''}
                aria-current={currentPage === id ? 'page' : undefined}
                onClick={e => { e.preventDefault(); onNavigate(id); }}
              >
                {label}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </nav>
  );
};
