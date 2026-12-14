"use client";

import Link from "next/link";
import { ArchLogo } from "@/components/arch-logo";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { AppSidebar } from "@/components/app-sidebar";
import { Separator } from "@/components/ui/separator";
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { usePersona } from "@/lib/persona";

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  const { me, ready, people } = usePersona();
  const router = useRouter();
  const signedOut = ready && people.length > 0 && !me;

  useEffect(() => {
    if (signedOut) router.replace("/sign-in");
  }, [signedOut, router]);

  if (!ready || !me) {
    return <div className="min-h-screen bg-background" aria-busy="true" />;
  }

  return (
    // Keyed by account: pages the router keeps alive must not show one person's drafts to another.
    <SidebarProvider key={me.id}>
      <AppSidebar />
      <SidebarInset className="bg-background">
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-b bg-[#fffdfa] px-4 max-md:bg-rail max-md:text-white sm:px-6">
          <SidebarTrigger className="-ml-1" />
          <Link href="/" className="flex items-center gap-1 text-lg font-extrabold md:hidden">
            <ArchLogo className="w-9" onDark />
            Shetu{" "}
            <span lang="bn" className="font-bangla text-rail-text">
              সেতু
            </span>
          </Link>
          <Separator orientation="vertical" className="mr-1 data-[orientation=vertical]:h-4 max-md:hidden" />
          <span className="hidden truncate text-[13px] font-semibold md:block">
            {me.organization.replace(" (synthetic)", "")}
          </span>
          <span className="ml-auto inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold md:text-muted-foreground">
            <span className="size-1.5 rounded-full bg-gold" />
            <span>
              Synthetic <span className="max-[365px]:sr-only">demo </span>data
            </span>
          </span>
        </header>
        <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <p className="mb-3 text-xs text-muted-foreground md:hidden">
            {me.organization.replace(" (synthetic)", "")}
          </p>
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}
