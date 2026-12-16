import clsx from "clsx";
import { AlertCircle, Loader2 } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

import { Avatar as UIAvatar, AvatarFallback } from "@/components/ui/avatar";
import { Button as UIButton } from "@/components/ui/button";

/** A content surface: white card, hairline border. */
export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section className={clsx("min-w-0 rounded-xl border bg-card text-card-foreground", className)}>
      {children}
    </section>
  );
}

export function PanelHeader({
  title,
  description,
  actions,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={clsx(
        "flex flex-wrap items-center justify-between gap-3 border-b px-4 py-4 sm:px-5",
        className &&
          "rounded-t-xl text-ink [&_a]:text-inherit [&_a:focus-visible]:outline-current [&_p]:text-inherit",
        className,
      )}
    >
      <div className="min-w-0 flex-1 basis-40">
        <h2 className="text-lg leading-6 font-bold tracking-tight">{title}</h2>
        {description && <p className="mt-0.5 text-[13px] text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex max-w-full flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

type ButtonProps = Omit<ComponentProps<typeof UIButton>, "variant" | "size"> & {
  variant?: "primary" | "secondary" | "ghost";
  size?: "sm" | "md";
  busy?: boolean;
  /** Why the button is disabled. It becomes the button's title: shown on hover and read out as its
   * description. Put visible text beside it too where the reason matters (the Why component). */
  why?: string;
};

const VARIANT = { primary: "default", secondary: "outline", ghost: "ghost" } as const;

export function Button({
  variant = "primary",
  size = "md",
  busy,
  disabled,
  why,
  children,
  ...rest
}: ButtonProps) {
  const explained = Boolean(disabled && why);
  return (
    <UIButton
      {...rest}
      title={explained ? why : rest.title}
      variant={VARIANT[variant]}
      size={size === "md" ? "lg" : "sm"}
      disabled={disabled || busy}
    >
      {busy && <Loader2 className="animate-spin" aria-hidden />}
      {children}
    </UIButton>
  );
}

/** The reason an action is unavailable, in words, next to the action. */
export function Why({ children }: { children: ReactNode }) {
  return (
    <p role="note" className="text-xs text-muted-foreground">
      {children}
    </p>
  );
}

export type Tone = "neutral" | "crimson" | "gold" | "leaf";

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span
      className={clsx(
        "inline-flex min-h-6 items-center gap-1 rounded px-2 text-xs font-semibold ring-1 ring-inset",
        tone === "neutral" && "bg-secondary text-ink-2 ring-border",
        tone === "crimson" && "bg-blush text-crimson-ink ring-rose/60",
        tone === "gold" && "bg-gold-soft text-gold-ink ring-gold/30",
        tone === "leaf" && "bg-leaf-soft text-leaf ring-leaf/20",
      )}
    >
      {children}
    </span>
  );
}

export function initials(name: string) {
  return name
    .replace(/^Dr\.\s*/, "")
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0])
    .join("");
}

export function Avatar({ name, size = "md" }: { name: string; size?: "sm" | "md" | "lg" }) {
  return (
    <UIAvatar
      className={clsx(size === "sm" && "size-6", size === "md" && "size-8", size === "lg" && "size-10")}
    >
      <AvatarFallback
        className={clsx(
          "font-semibold",
          [
            "bg-blush text-crimson-ink",
            "bg-[#e3efe8] text-[#265142]",
            "bg-[#f0e7da] text-[#68481f]",
            "bg-[#ebe6ed] text-[#564657]",
          ][name.charCodeAt(0) % 4],
          size === "sm" ? "text-[10px]" : size === "md" ? "text-xs" : "text-sm",
        )}
      >
        {initials(name)}
      </AvatarFallback>
    </UIAvatar>
  );
}

export function ErrorNote({ message }: { message: string | null | undefined }) {
  if (!message) return null;
  return (
    <p
      role="alert"
      className="mt-3 flex items-start gap-2 rounded-lg bg-blush px-3 py-2.5 text-[13px] text-crimson-ink"
    >
      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
      {message}
    </p>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="px-4 py-6 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-sm text-[13px] text-muted-foreground">{children}</div>}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[26px] leading-tight font-extrabold tracking-[-0.02em] text-balance">{title}</h1>
        {description && <p className="mt-1 text-[13px] text-muted-foreground">{description}</p>}
      </div>
      {actions}
    </div>
  );
}
