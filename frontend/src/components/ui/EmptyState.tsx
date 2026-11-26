import type { ReactNode } from 'react';

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  asCard?: boolean;
}

export function EmptyState({ icon, title, description, action, asCard = true }: EmptyStateProps) {
  return (
    <div className={`empty-state ${asCard ? 'card' : ''}`.trim()}>
      {icon && <div className="empty-state__icon" aria-hidden="true">{icon}</div>}
      <h3>{title}</h3>
      <p className="text-secondary text-sm">{description}</p>
      {action}
    </div>
  );
}
