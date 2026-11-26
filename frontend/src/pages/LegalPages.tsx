/**
 * LegalPages.tsx - Terms of Service & Privacy Policy drafts.
 */
import React from 'react';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Alert } from '../components/ui/Alert';
import { Stack } from '../components/layout/Stack';

export const TermsPage: React.FC = () => (
  <div className="page-content">
    <Container size="md">
      <Stack gap={6}>
        <PageHeader eyebrow="Legal Draft" title="Terms of Service" />
        <Alert variant="warning" role="note">
          Draft for institutional/legal review. Items marked [DRAFT] must be completed before public commercial release.
        </Alert>
        <Card className="stack stack--4 text-sm">
          <section className="stack stack--2">
            <h2>1. Scope of Prototype</h2>
            <p className="text-secondary">
              AgriBiochar Intelligence is an academic software-only prototype providing estimated crop-residue coverage,
              biomass approximations, spectral proxies, biochar yield estimates, and decision-support advisories.
            </p>
          </section>
          <section className="stack stack--2">
            <h2>2. No Agronomic or Financial Warranty</h2>
            <p className="text-secondary">
              Outputs are non-certified estimates. Do not execute crop management, fertilizer substitution, or carbon credit
              transactions solely on this platform without laboratory verification and professional advice.
            </p>
          </section>
          <section className="stack stack--2">
            <h2>3. Image Handling & Third-Party Processing</h2>
            <p className="text-secondary">
              Uploaded images are decoded in memory for analysis and are not permanently persisted by default. When enabled,
              computed numeric metrics (never raw photos) may be sent to Google Gemini for advisory text generation.
            </p>
          </section>
          <section className="stack stack--2">
            <h2>4. Liability & Contact</h2>
            <p className="text-secondary">
              [DRAFT: Insert institutional jurisdiction, limitation of liability wording, and project contact address.]
            </p>
          </section>
        </Card>
      </Stack>
    </Container>
  </div>
);

export const PrivacyPage: React.FC = () => (
  <div className="page-content">
    <Container size="md">
      <Stack gap={6}>
        <PageHeader eyebrow="Privacy Draft" title="Privacy Policy" />
        <Alert variant="warning" role="note">
          Draft notice for academic evaluation. Confirm retention and server log policies before external deployment.
        </Alert>
        <Card className="stack stack--4 text-sm">
          <section className="stack stack--2">
            <h2>Data Collected</h2>
            <ul style={{ paddingLeft: '1.25rem', lineHeight: 1.75 }} className="text-secondary">
              <li>Uploaded JPEG/PNG photographs (transient memory processing during request).</li>
              <li>Entered agronomic parameters (crop type, area, stubble height, calculator inputs).</li>
              <li>Optional user account registration credentials and saved summary analysis metrics.</li>
            </ul>
          </section>
          <section className="stack stack--2">
            <h2>Third-Party Advisory API</h2>
            <p className="text-secondary">
              Only computed numeric metrics and crop descriptors are sent to Google Gemini when generating optional AI
              advisories or assistant answers; fallback templates operate offline when unavailable.
            </p>
          </section>
          <section className="stack stack--2">
            <h2>Your Rights</h2>
            <p className="text-secondary">
              [DRAFT: Insert contact mechanism for data access, export, and deletion requests under applicable regulations.]
            </p>
          </section>
        </Card>
      </Stack>
    </Container>
  </div>
);
