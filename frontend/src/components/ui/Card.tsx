import type { HTMLAttributes, ReactNode } from 'react';

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
}

export function Card({ children, className = '', ...props }: CardProps) {
  return <div className={`ui-card ${className}`.trim()} {...props}>{children}</div>;
}

export function CardHeader({ children, className = '', ...props }: CardProps) {
  return <div className={`ui-card__header ${className}`.trim()} {...props}>{children}</div>;
}
