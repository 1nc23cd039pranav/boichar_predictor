import type { ReactNode } from 'react';

export type AlertVariant = 'info' | 'success' | 'warning' | 'danger' | 'simulated';

export interface AlertProps {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
  className?: string;
  role?: 'alert' | 'status' | 'note';
}

export function Alert({ variant = 'info', title, children, className = '', role = 'status' }: AlertProps) {
  return (
    <div className={`alert alert--${variant} ${className}`.trim()} role={role}>
      <div>
        {title && <strong>{title} </strong>}
        {children}
      </div>
    </div>
  );
}
