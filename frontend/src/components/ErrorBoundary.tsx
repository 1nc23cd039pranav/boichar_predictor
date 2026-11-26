/**
 * ErrorBoundary.tsx - Production-safe fallback UI for runtime & React Router errors.
 */
import React from 'react';
import { isRouteErrorResponse, Link, useRouteError } from 'react-router-dom';

interface ErrorBoundaryState {
  hasError: boolean;
}

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <FallbackCard
          title="Something went wrong"
          message="The page ran into an unexpected display issue. Please reload or return home."
          onRetry={() => this.setState({ hasError: false })}
        />
      );
    }
    return this.props.children;
  }
}

export const RouteErrorFallback: React.FC = () => {
  const err = useRouteError();
  let title = 'Unable to load this page';
  let message =
    'A temporary network or browser caching issue occurred while loading this view. Reloading usually resolves it.';

  if (isRouteErrorResponse(err)) {
    title = `${err.status} — ${err.statusText || 'Page Error'}`;
    message = typeof err.data === 'string' && err.data ? err.data : message;
  }

  return <FallbackCard title={title} message={message} />;
};

function FallbackCard({
  title,
  message,
  onRetry,
}: {
  title: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="page-center">
      <div className="card stack stack--4" style={{ maxWidth: 460, textAlign: 'center' }}>
        <h1 style={{ fontSize: 'var(--text-2xl)' }}>{title}</h1>
        <p className="text-sm text-secondary">{message}</p>
        <div className="cluster" style={{ justifyContent: 'center' }}>
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => {
              if (onRetry) {
                onRetry();
              } else {
                window.location.reload();
              }
            }}
          >
            {onRetry ? 'Try again' : 'Reload page'}
          </button>
          <Link to="/" className="btn btn--outline">
            Go home
          </Link>
        </div>
      </div>
    </div>
  );
}
