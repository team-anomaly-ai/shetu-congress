"use client";

import Link from "next/link";
import { ArchLogo } from "@/components/arch-logo";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { AppSidebar } from "@/components/app-sidebar";
import { AiSource } from "@/components/server-status";
import { Button } from "@/components/shared";
import { Separator } from "@/components/ui/separator";
import { TourBar } from "@/components/tour";
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { usePersona } from "@/lib/persona";

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  const { me, ready, people, failed, retry, simulation } = usePersona();
  const router = useRouter();
  const signedOut = ready && people.length > 0 && !me;

  useEffect(() => {
    if (signedOut) router.replace("/sign-in");
  }, [signedOut, router]);

  if (ready && failed && people.length === 0) {
    return (
      <main className="grid min-h-screen place-items-center bg-background px-4 text-center">
        <div>
          <h1 className="font-medium">Could not reach the server</h1>
          <p className="mx-auto mt-1 mb-4 max-w-sm text-[13px] text-muted-foreground">
            Check your connection. A sleeping demo server can also take a minute to wake.
          </p>
          <Button onClick={retry}>Try again</Button>
        </div>
      </main>
    );
  }

  if (!ready || !me) {
    return <div className="min-h-screen bg-background" aria-busy="true" />;
  }

  return (
    // Keyed by account: pages the router keeps alive must not show one person's drafts to another.
    <SidebarProvider key={me.id}>
      <AppSidebar />
      <SidebarInset className="min-w-0 bg-background">
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-b bg-[#fffdfa] px-4 max-md:bg-rail max-md:text-white sm:px-6">
          <SidebarTrigger className="-ml-1" />
          <Link href="/" className="flex items-center gap-2 text-lg font-semibold md:hidden">
            <ArchLogo className="w-9" onDark />
            Shetu{" "}
            <span lang="bn" className="font-bangla text-rose">
              সেতু
            </span>
          </Link>
          <Separator orientation="vertical" className="mr-1 data-[orientation=vertical]:h-4 max-md:hidden" />
          <span className="hidden truncate text-[13px] font-semibold md:block">
            {me.organization.replace(" (synthetic)", "")}
          </span>
          <span className="ml-auto hidden min-w-0 truncate sm:block">
            <AiSource />
          </span>
          <span className="ml-auto inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold sm:ml-3 md:text-muted-foreground">
            <span className="size-1.5 rounded-full bg-gold" />
            <span>
              Synthetic <span className="max-[365px]:sr-only">demo </span>data
            </span>
          </span>
        </header>
        {!simulation && <TourBar />}
        <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <p className="mb-3 text-xs text-muted-foreground md:hidden">
            {me.organization.replace(" (synthetic)", "")}
          </p>
          <p className="mb-3 empty:hidden sm:hidden">
            <AiSource />
          </p>
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}
