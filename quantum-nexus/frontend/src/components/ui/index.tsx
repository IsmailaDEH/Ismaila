/** Primitives d'interface (accessibles au clavier, thémables via les variables CSS). */
import clsx from "clsx";
import { Loader2 } from "lucide-react";
import {
  forwardRef,
  useCallback,
  useEffect,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

export { clsx };

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size; loading?: boolean; icon?: ReactNode }
>(function Button({ variant = "secondary", size = "md", loading, icon, className, children, disabled, ...rest }, ref) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={clsx(
        "inline-flex items-center justify-center gap-1.5 rounded-lg font-medium whitespace-nowrap transition-colors select-none",
        "disabled:opacity-50 disabled:cursor-not-allowed",
        size === "sm" ? "h-7 px-2.5 text-xs" : "h-9 px-3.5 text-sm",
        variant === "primary" &&
          "text-white bg-[linear-gradient(135deg,var(--accent),var(--accent-2))] hover:brightness-110 shadow-[0_6px_20px_-8px_var(--accent)]",
        variant === "secondary" && "bg-elev border border-line hover:border-line-strong hover:bg-sunken text-fg",
        variant === "ghost" && "text-muted hover:text-fg hover:bg-sunken",
        variant === "danger" && "text-err border border-line hover:bg-[color-mix(in_srgb,var(--err)_12%,transparent)]",
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
});

export function IconButton({
  label,
  children,
  className,
  active,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string; active?: boolean }) {
  return (
    <button
      aria-label={label}
      title={label}
      className={clsx(
        "inline-flex size-8 items-center justify-center rounded-lg text-muted hover:text-fg hover:bg-sunken transition-colors",
        active && "text-accent bg-[var(--accent-soft)]",
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
}

export function Panel({
  title,
  actions,
  children,
  className,
  bodyClassName,
  icon,
}: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
  icon?: ReactNode;
}) {
  return (
    <section className={clsx("qn-panel flex flex-col min-w-0", className)}>
      {(title || actions) && (
        <header className="flex items-center gap-2 px-4 h-11 border-b border-line shrink-0">
          {icon && <span className="text-accent">{icon}</span>}
          {title && <h2 className="text-[13px] font-semibold tracking-wide text-fg truncate">{title}</h2>}
          <div className="ml-auto flex items-center gap-1">{actions}</div>
        </header>
      )}
      <div className={clsx("p-4 min-h-0", bodyClassName)}>{children}</div>
    </section>
  );
}

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: "neutral" | "accent" | "violet" | "ok" | "warn" | "err";
  className?: string;
}) {
  const tones: Record<string, string> = {
    neutral: "text-muted bg-sunken border-line",
    accent: "text-accent bg-[var(--accent-soft)] border-transparent",
    violet: "text-accent2 bg-[var(--violet-soft)] border-transparent",
    ok: "text-ok bg-[color-mix(in_srgb,var(--ok)_12%,transparent)] border-transparent",
    warn: "text-warn bg-[color-mix(in_srgb,var(--warn)_12%,transparent)] border-transparent",
    err: "text-err bg-[color-mix(in_srgb,var(--err)_12%,transparent)] border-transparent",
  };
  return (
    <span className={clsx("inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-medium", tones[tone], className)}>
      {children}
    </span>
  );
}

const fieldCls =
  "w-full rounded-lg border border-line bg-sunken px-2.5 text-sm text-fg placeholder:text-faint focus:border-accent focus:outline-none transition-colors";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...p }, ref) {
  return <input ref={ref} className={clsx(fieldCls, "h-9", className)} {...p} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, ...p },
  ref,
) {
  return <textarea ref={ref} className={clsx(fieldCls, "py-2 leading-relaxed", className)} {...p} />;
});

export function Select({ className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={clsx(fieldCls, "h-9 pr-7", className)} {...p}>
      {children}
    </select>
  );
}

export function Label({ children, htmlFor, hint }: { children: ReactNode; htmlFor?: string; hint?: ReactNode }) {
  return (
    <label htmlFor={htmlFor} className="flex items-baseline justify-between gap-2 text-xs font-medium text-muted mb-1">
      <span>{children}</span>
      {hint && <span className="text-faint font-normal">{hint}</span>}
    </label>
  );
}

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  className,
}: {
  tabs: { id: T; label: ReactNode; icon?: ReactNode; count?: number }[];
  value: T;
  onChange: (v: T) => void;
  className?: string;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: React.KeyboardEvent, i: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const j = (i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length;
    onChange(tabs[j].id);
    refs.current[j]?.focus();
  };
  return (
    <div role="tablist" className={clsx("flex items-center gap-0.5 rounded-lg bg-sunken p-0.5 border border-line", className)}>
      {tabs.map((t, i) => (
        <button
          key={t.id}
          ref={(el) => {
            refs.current[i] = el;
          }}
          role="tab"
          aria-selected={value === t.id}
          tabIndex={value === t.id ? 0 : -1}
          onKeyDown={(e) => onKey(e, i)}
          onClick={() => onChange(t.id)}
          className={clsx(
            "inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md text-xs font-medium transition-colors whitespace-nowrap",
            value === t.id ? "bg-panel text-fg shadow-sm border border-line" : "text-muted hover:text-fg border border-transparent",
          )}
        >
          {t.icon}
          {t.label}
          {t.count != null && <span className="text-faint">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={clsx("size-4 animate-spin text-accent", className)} aria-label="loading" />;
}

export function Empty({ icon, title, children, action }: { icon?: ReactNode; title: ReactNode; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-6 gap-2">
      {icon && <div className="text-faint mb-1">{icon}</div>}
      <div className="text-sm font-medium text-fg">{title}</div>
      {children && <div className="text-xs text-muted max-w-sm leading-relaxed">{children}</div>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

/** Panneaux redimensionnables (souris + clavier sur la poignée). */
export function Split({
  left,
  right,
  initial = 0.5,
  min = 0.15,
  direction = "horizontal",
  storageKey,
  className,
}: {
  left: ReactNode;
  right: ReactNode;
  initial?: number;
  min?: number;
  direction?: "horizontal" | "vertical";
  storageKey?: string;
  className?: string;
}) {
  const [frac, setFrac] = useState<number>(() => {
    if (storageKey) {
      try {
        const v = Number(localStorage.getItem(`qn.split.${storageKey}`));
        if (v > 0 && v < 1) return v;
      } catch {
        /* ignore */
      }
    }
    return initial;
  });
  const box = useRef<HTMLDivElement>(null);
  const horiz = direction === "horizontal";
  const clamp = useCallback((f: number) => Math.min(1 - min, Math.max(min, f)), [min]);
  useEffect(() => {
    if (storageKey) {
      try {
        localStorage.setItem(`qn.split.${storageKey}`, String(frac));
      } catch {
        /* ignore */
      }
    }
  }, [frac, storageKey]);
  const onDown = (e: React.PointerEvent) => {
    e.preventDefault();
    const el = box.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const move = (ev: PointerEvent) => setFrac(clamp(horiz ? (ev.clientX - r.left) / r.width : (ev.clientY - r.top) / r.height));
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      document.body.style.cursor = "";
    };
    document.body.style.cursor = horiz ? "col-resize" : "row-resize";
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };
  const onKey = (e: React.KeyboardEvent) => {
    const dec = horiz ? "ArrowLeft" : "ArrowUp";
    const inc = horiz ? "ArrowRight" : "ArrowDown";
    if (e.key === dec) setFrac((f) => clamp(f - 0.03));
    if (e.key === inc) setFrac((f) => clamp(f + 0.03));
  };
  return (
    <div ref={box} className={clsx("flex min-h-0 min-w-0", horiz ? "flex-row" : "flex-col", className)}>
      <div style={{ flexBasis: `${frac * 100}%` }} className="min-w-0 min-h-0 flex flex-col shrink-0 grow-0">
        {left}
      </div>
      <div
        role="separator"
        aria-orientation={horiz ? "vertical" : "horizontal"}
        aria-valuenow={Math.round(frac * 100)}
        tabIndex={0}
        onPointerDown={onDown}
        onKeyDown={onKey}
        className={clsx(
          "shrink-0 group relative flex items-center justify-center",
          horiz ? "w-2 cursor-col-resize" : "h-2 cursor-row-resize",
        )}
      >
        <div className={clsx("rounded-full bg-line group-hover:bg-accent transition-colors", horiz ? "w-px h-full" : "h-px w-full")} />
      </div>
      <div className="min-w-0 min-h-0 flex-1 flex flex-col">{right}</div>
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", key);
    setTimeout(() => ref.current?.querySelector<HTMLElement>("input,textarea,select,button")?.focus(), 0);
    return () => {
      window.removeEventListener("keydown", key);
      prev?.focus();
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-[2px]" onMouseDown={onClose}>
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-label={typeof title === "string" ? title : undefined}
        onMouseDown={(e) => e.stopPropagation()}
        className={clsx("qn-panel qn-fade-in w-full max-h-[90vh] flex flex-col", wide ? "max-w-3xl" : "max-w-lg")}
      >
        <header className="flex items-center h-12 px-5 border-b border-line">
          <h2 className="text-sm font-semibold">{title}</h2>
        </header>
        <div className="p-5 overflow-y-auto">{children}</div>
        {footer && <footer className="flex justify-end gap-2 px-5 py-3 border-t border-line">{footer}</footer>}
      </div>
    </div>
  );
}

/** Nombre formaté de façon scientifique lisible. */
export function fmt(v: number | null | undefined, digits = 5): string {
  if (v == null || Number.isNaN(v)) return "—";
  if (v === 0) return "0";
  const a = Math.abs(v);
  if (a >= 1e5 || a < 1e-3) return v.toExponential(Math.max(1, digits - 2)).replace("e", "×10^").replace(/\^\+?(-?)0*(\d+)/, "^$1$2");
  return Number(v.toPrecision(digits)).toString();
}

export function KeyHint({ children }: { children: ReactNode }) {
  return <kbd className="rounded border border-line bg-sunken px-1 py-px font-mono text-[10px] text-muted">{children}</kbd>;
}
