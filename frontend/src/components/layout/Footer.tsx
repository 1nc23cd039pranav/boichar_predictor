import { Link } from 'react-router-dom';
import { Container } from './Container';

export function Footer() {
  return (
    <footer className="footer">
      <Container className="footer__inner">
        <p className="footer__copy">
          AgriBiochar Intelligence — decision-support research prototype. All outputs are estimates
          derived from software models and mathematical assumptions, not validated laboratory measurements.
        </p>
        <nav className="footer__links" aria-label="Footer navigation">
          <Link to="/method">Methodology</Link>
          <Link to="/accuracy">Accuracy & Limits</Link>
          <Link to="/terms">Terms</Link>
          <Link to="/privacy">Privacy</Link>
        </nav>
      </Container>
    </footer>
  );
}
