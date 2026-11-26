import type { HTMLAttributes, ReactNode } from 'react';

export interface StackProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  gap?: 2 | 3 | 4 | 6 | 8 | 10 | 12;
}

export function Stack({ children, gap = 4, className = '', ...props }: StackProps) {
  return (
    <div className={`stack stack--${gap} ${className}`.trim()} {...props}>
      {children}
    </div>
  );
}
