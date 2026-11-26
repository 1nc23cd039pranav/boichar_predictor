import type { HTMLAttributes, ReactNode } from 'react';

export interface GridProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  cols?: 2 | 3 | 4 | 'auto';
}

export function Grid({ children, cols = 'auto', className = '', ...props }: GridProps) {
  return (
    <div className={`grid grid--${cols} ${className}`.trim()} {...props}>
      {children}
    </div>
  );
}
