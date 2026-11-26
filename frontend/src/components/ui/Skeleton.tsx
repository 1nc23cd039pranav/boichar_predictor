export interface SkeletonProps {
  height?: number | string;
  className?: string;
  label?: string;
}

export function Skeleton({ height = 120, className = '', label = 'Loading content' }: SkeletonProps) {
  return <div className={`skeleton ${className}`.trim()} style={{ height }} aria-label={label} role="status" />;
}
