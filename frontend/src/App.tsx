/**
 * App.tsx - Root component with simple client-side routing via state.
 */
import { useState } from 'react';
import './index.css';
import { Nav }          from './components/Nav';
import { AnalyzePage }  from './pages/AnalyzePage';
import { MethodPage }   from './pages/MethodPage';
import { AccuracyPage } from './pages/AccuracyPage';
import { TermsPage, PrivacyPage } from './pages/LegalPages';

type Page = 'analyze' | 'method' | 'accuracy' | 'terms' | 'privacy';

export default function App() {
  const [page, setPage] = useState<Page>('analyze');

  const renderPage = () => {
    switch (page) {
      case 'analyze':  return <AnalyzePage />;
      case 'method':   return <MethodPage />;
      case 'accuracy': return <AccuracyPage />;
      case 'terms':    return <TermsPage />;
      case 'privacy':  return <PrivacyPage />;
      default:         return <AnalyzePage />;
    }
  };

  return (
    <>
      <Nav currentPage={page} onNavigate={p => setPage(p as Page)} />
      <main id="main-content" tabIndex={-1}>
        {renderPage()}
      </main>
      <footer className="footer">
        <div className="container footer__inner">
          <nav aria-label="Footer navigation">
            <ul className="footer__links" role="list">
              <li><a href="#" onClick={e => { e.preventDefault(); setPage('method'); }}>Method</a></li>
              <li><a href="#" onClick={e => { e.preventDefault(); setPage('accuracy'); }}>Accuracy</a></li>
              <li><a href="#" onClick={e => { e.preventDefault(); setPage('terms'); }}>Terms of Service</a></li>
              <li><a href="#" onClick={e => { e.preventDefault(); setPage('privacy'); }}>Privacy Policy</a></li>
            </ul>
          </nav>
          <p className="footer__copy">
            Agri-Residue Biochar Platform — research prototype. All outputs are estimates.
            Not a validated agronomic prescription.
          </p>
        </div>
      </footer>
    </>
  );
}
