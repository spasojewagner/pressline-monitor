import type { ReactNode } from "react";

export const pct = (value: number) => `${(value * 100).toFixed(1)}%`;
export const number = (value: number) =>
  new Intl.NumberFormat("en-US").format(Math.round(value));
export const label = (value: string) =>
  value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (s) => s.toUpperCase());

export function Badge({ value }: { value: string }) {
  return (
    <span className={`badge ${value.toLowerCase()}`}>
      <span aria-hidden="true" className="status-dot" />
      {label(value)}
    </span>
  );
}
export function Metric({
  title,
  value,
  note,
  children,
}: {
  title: string;
  value: string;
  note: string;
  children?: ReactNode;
}) {
  return (
    <article className="metric">
      <div className="eyebrow">{title}</div>
      <div className="metric-value">
        {value}
        {children}
      </div>
      <div className="muted">{note}</div>
    </article>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
export function ErrorBox({ error }: { error: Error | null }) {
  return error ? (
    <div role="alert" className="error">
      {error.message}
    </div>
  ) : null;
}
export function Progress({ remaining }: { remaining: number }) {
  return (
    <div
      className="life-track"
      role="progressbar"
      aria-label="Die life remaining"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={remaining}
    >
      <div
        className={remaining < 20 ? "danger-fill" : ""}
        style={{ width: `${Math.max(0, Math.min(100, remaining))}%` }}
      />
    </div>
  );
}
