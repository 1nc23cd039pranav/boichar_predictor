import type { ReactNode } from 'react';

export interface FormFieldProps {
  id?: string;
  label: string;
  hint?: string;
  error?: string;
  children: ReactNode;
}

export function FormField({ id, label, hint, error, children }: FormFieldProps) {
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      {children}
      {hint && !error && <span className="field__hint">{hint}</span>}
      {error && (
        <span id={id ? `${id}-error` : undefined} className="field__error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}
