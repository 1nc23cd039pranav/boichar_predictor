/**
 * App.tsx - Single-page analysis experience.
 */
import './index.css';
import { Nav } from './components/Nav';
import { AnalyzePage } from './pages/AnalyzePage';

export default function App() {
  return (
    <div className="app-shell">
      <Nav />
      <main id="main-content" tabIndex={-1}>
        <AnalyzePage />
      </main>
      <footer className="footer">
        <div className="container footer__inner">
          <p className="footer__copy">
            Agri-Residue Biochar Platform — research prototype. All outputs are estimates.
            Not a validated agronomic prescription.
          </p>
        </div>
      </footer>
    </div>
  );
}
