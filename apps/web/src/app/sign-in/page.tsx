"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useLayoutEffect, useState } from "react";

import { orgsOf, sortPeople } from "@/components/account-switcher";
import { ArchLogo } from "@/components/arch-logo";
import { SignInScene } from "@/components/sign-in-scene";
import { StartTour } from "@/components/tour";
import { Avatar, Button, ErrorNote } from "@/components/shared";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { ROLE_LABEL } from "@/lib/labels";
import { DEMO_PASSWORD, usePersona } from "@/lib/persona";
import { useAiMode } from "@/lib/ai-mode";

/** For a first visit: who to sign in as, what to look at, and where that is. */
const SUGGESTED = [
  { id: "rafiq", look: "check a cover plan against the rules", path: "/leaves/leave-mahmud" },
  { id: "nusrat", look: "try the handover interview", path: "/leaves/leave-nusrat" },
  { id: "imran", look: "back from leave: what changed", path: "/leaves/leave-imran" },
  { id: "farzana", look: "who still owes mandatory leave", path: "/compliance" },
];

export default function SignInPage() {
  // AI NOTE: with cacheComponents the router keeps a left page alive, state and all, so without this
  // key the form comes back with its button still busy. See preserving-ui-state.md in the Next docs.
  const { bfcacheId } = useRouter();
  return (
    <Suspense>
      <SignIn key={bfcacheId} />
    </Suspense>
  );
}

function SignIn() {
  const { people, choose } = usePersona();
  const router = useRouter();
  const params = useSearchParams();
  const ai = useAiMode();
  const [username, setUsername] = useState(params.get("user") ?? "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [landing, setLanding] = useState("/");
  const [busy, setBusy] = useState(false);
  // The button stays busy while the next page opens. The router keeps this page alive, so without
  // this cleanup the Back button would return to a button that spins for ever.
  useLayoutEffect(() => () => setBusy(false), []);
  const signIn = (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    choose(username.trim(), password)
      .then(() => router.push(landing))
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Wrong username or password.");
        setBusy(false);
      });
  };
  const fill = (id: string, path = "/") => {
    setUsername(id);
    setLanding(path);
    setPassword(DEMO_PASSWORD);
    setError(null);
  };
  const suggested = SUGGESTED.flatMap((s) => {
    const person = people.find((p) => p.id === s.id);
    return person ? [{ ...s, person }] : [];
  });

  return (
    <div className="grid min-h-dvh lg:h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:overflow-hidden">
      <aside className="relative hidden flex-col justify-between gap-6 overflow-hidden bg-[linear-gradient(180deg,var(--color-crimson-deep)_45%,var(--color-crimson)_82%,var(--color-crimson-ink)_100%)] p-10 text-white lg:flex lg:h-dvh">
        <div className="flex items-center gap-3">
          <ArchLogo onDark className="h-auto w-12" />
          <span className="text-lg font-semibold">
            Shetu <span className="font-bangla text-rose">সেতু</span>
          </span>
        </div>
        <div className="max-w-lg">
          <p className="text-[clamp(2.25rem,3.6vw,3.25rem)] leading-[1.06] font-bold tracking-[-0.03em] text-balance">
            Map the job. Hold the role. <span className="text-rose">Guard the return.</span>
          </p>
          <p className="mt-5 max-w-md text-[15px] leading-relaxed text-white/90">
            Shetu keeps a job safe while its owner is on leave. It finds the work nobody wrote down, checks
            every cover plan against clear rules, and makes sure nothing moves for good without the
            employee&rsquo;s agreement.
          </p>
        </div>
        <div>
          <SignInScene />
          <p className="mt-6 text-xs text-white/80">
            Built for maternity leave. Works for any planned leave, and never asks why.
          </p>
        </div>
      </aside>

      {/* `relative` keeps the people search's visually hidden label inside this scroller. Without it the
          label is placed against the page, stretches it past the screen and adds a second scrollbar. */}
      <main className="relative flex justify-center bg-background px-4 py-8 sm:px-8 lg:h-dvh lg:overflow-y-auto">
        <div className="my-auto w-full max-w-md">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <ArchLogo className="h-6 w-auto" />
            <span className="text-lg font-semibold">Shetu</span>
          </div>
          <h1 className="text-2xl font-semibold tracking-[-0.02em]">Try Shetu</h1>
          <section className="mt-4 rounded-xl border border-line bg-white p-4">
            <h2 className="font-bold">Guided tour</h2>
            <p className="mt-1 mb-3 text-sm text-muted-foreground">
              Follow Nusrat’s handover in 15 steps with{" "}
              <b className="text-ink">prepared replies, not live AI</b>. No sign-in, and nothing is saved.
            </p>
            <a
              href="/tour"
              className="inline-flex min-h-10 items-center rounded-lg bg-crimson px-4 text-sm font-bold text-white hover:bg-crimson-ink"
            >
              Take the guided tour
            </a>
          </section>
          <section className="mt-3 rounded-xl border border-line bg-white p-4">
            <h2 className="font-bold">Live app</h2>
            <p className="mt-1 mb-3 text-sm text-muted-foreground">
              The real shared workspace.{" "}
              <b className="text-ink">
                {ai === "live"
                  ? "It works with live AI."
                  : ai === "prepared"
                    ? "It supports live AI. This copy is set to prepared replies."
                    : "It supports live AI."}
              </b>{" "}
              Changes are saved and other visitors see them. You start as a demo manager, with a short guide
              you can close.
            </p>
            <StartTour
              autoFocus={params.get("from") === "tour"}
              className="inline-flex min-h-10 items-center rounded-lg border-2 border-crimson bg-white px-4 text-sm font-bold text-crimson-ink hover:bg-blush disabled:opacity-70"
            >
              Try the live app
            </StartTour>
          </section>
          <h2 className="mt-5 text-lg font-semibold">Sign in to Shetu</h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            Or sign in with any demo account and explore the live app on your own.
          </p>
          <form className="mt-5 grid gap-3" onSubmit={signIn}>
            <label className="grid gap-1.5 text-xs font-semibold text-ink-2">
              Username
              <input
                name="username"
                autoComplete="username"
                value={username}
                onChange={(e) => {
                  setUsername(e.target.value);
                  setLanding("/");
                }}
                className="h-10 rounded-lg border border-line-strong bg-panel px-3 text-[14px] font-normal text-foreground outline-none focus:border-crimson"
              />
            </label>
            <label className="grid gap-1.5 text-xs font-semibold text-ink-2">
              Password
              <input
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="h-10 rounded-lg border border-line-strong bg-panel px-3 text-[14px] font-normal text-foreground outline-none focus:border-crimson"
              />
            </label>
            <Button
              type="submit"
              busy={busy}
              disabled={!username.trim() || !password}
              why="Enter a username and a password."
            >
              Sign in
            </Button>
            {(!username.trim() || !password) && !busy && (
              <p role="note" className="-mt-1 text-xs text-muted-foreground">
                Enter a username and a password, or pick a demo account below to fill them in.
              </p>
            )}
            <ErrorNote message={error ?? undefined} />
          </form>

          <p className="mt-6 text-xs leading-relaxed text-muted-foreground">
            <span className="font-semibold text-foreground">Demo accounts for judges.</span> Pick one to fill
            the form. Every demo account uses the password{" "}
            <span className="font-semibold whitespace-nowrap text-foreground">{DEMO_PASSWORD}</span>.{" "}
          </p>

          <Command className="mt-3 rounded-xl border bg-card">
            <CommandInput placeholder="Search people" />
            <CommandList className="max-h-[clamp(8.5rem,calc(100dvh-31.5rem),18rem)]">
              <CommandEmpty>No one by that name.</CommandEmpty>
              {suggested.length > 0 && (
                <CommandGroup heading="Suggested">
                  {suggested.map(({ person: p, look, path }) => (
                    <CommandItem
                      key={p.id}
                      value={`${p.name} ${ROLE_LABEL[p.role]} ${p.job_title} ${p.organization} ${look}`}
                      onSelect={() => fill(p.id, path)}
                      className="gap-2.5"
                    >
                      <Avatar name={p.name} size="sm" />
                      <span className="grid min-w-0 flex-1 leading-tight">
                        <span className="truncate text-[13px] font-medium">{p.name}</span>
                        <span className="truncate text-2xs text-muted-foreground">
                          {ROLE_LABEL[p.role]} · {look}
                        </span>
                      </span>
                    </CommandItem>
                  ))}
                </CommandGroup>
              )}
              {orgsOf(people).map((org) => (
                <CommandGroup key={org} heading={org}>
                  {sortPeople(
                    people.filter((p) => p.organization === org && !SUGGESTED.some((s) => s.id === p.id)),
                  ).map((p) => (
                    <CommandItem
                      key={p.id}
                      value={`${p.name} ${ROLE_LABEL[p.role]} ${p.job_title} ${org}`}
                      onSelect={() => fill(p.id)}
                      className="gap-2.5"
                    >
                      <Avatar name={p.name} size="sm" />
                      <span className="flex-1 truncate text-[13px] font-medium">{p.name}</span>
                      <span className="text-2xs text-muted-foreground">{ROLE_LABEL[p.role]}</span>
                    </CommandItem>
                  ))}
                </CommandGroup>
              ))}
            </CommandList>
          </Command>
          <p className="mt-4 text-center text-2xs text-muted-foreground">
            Synthetic demo data. Every person and organization here is invented.
          </p>
          <p className="mt-2 text-center text-2xs">
            <Link href="/docs" className="font-semibold text-crimson-ink underline-offset-2 hover:underline">
              How Shetu works, and what it cannot do yet
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
