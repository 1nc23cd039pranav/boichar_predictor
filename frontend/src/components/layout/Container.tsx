import type { HTMLAttributes, ReactNode } from 'react';

export interface ContainerProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  size?: 'sm' | 'md' | 'default';
}

export function Container({ children, size = 'default', className = '', ...props }: ContainerProps) {
  const sizeClass = size === 'default' ? '' : `container--${size}`;
  return (
    <div className={`container ${sizeClass} ${className}`.trim()} {...props}>
      {children}
    </div>
  );
}
