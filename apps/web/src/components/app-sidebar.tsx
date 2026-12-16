"use client";

import { CalendarRange, ClipboardCheck, LayoutDashboard, ScrollText, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar";

import { usePersona } from "@/lib/persona";

import { AccountSwitcher } from "./account-switcher";
import { ArchLogo } from "./arch-logo";
import { StartTour } from "./tour";

import { Illustration } from "./illustration";
const NAV: { href: string; label: string; icon: typeof Users; roles?: string[] }[] = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/leaves", label: "Leaves", icon: CalendarRange },
  { href: "/people", label: "People", icon: Users },
  { href: "/compliance", label: "Mandatory leave", icon: ClipboardCheck, roles: ["manager", "hr"] },
  { href: "/audit", label: "Audit log", icon: ScrollText },
];

function isActive(pathname: string | null, href: string) {
  if (pathname === null) return false;
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function Nav({ pathname }: { pathname: string | null }) {
  const { me } = usePersona();
  const { setOpenMobile } = useSidebar();
  return (
    <SidebarMenu className="gap-1">
      {NAV.filter((n) => !n.roles || (me && n.roles.includes(me.role))).map(({ href, label, icon: Icon }) => (
        <SidebarMenuItem key={href}>
          <SidebarMenuButton
            asChild
            isActive={isActive(pathname, href)}
            tooltip={label}
            className="h-11 gap-3 px-3 text-[15px] font-semibold data-[active=true]:font-bold [&>svg]:size-[18px]"
          >
            <Link
              href={href}
              onNavigate={() => setOpenMobile(false)}
              aria-current={isActive(pathname, href) ? "page" : undefined}
            >
              <Icon />
              <span>{label}</span>
            </Link>
          </SidebarMenuButton>
        </SidebarMenuItem>
      ))}
    </SidebarMenu>
  );
}

function CurrentNav() {
  return <Nav pathname={usePathname()} />;
}

export function AppSidebar() {
  const { simulation } = usePersona();
  const { setOpenMobile } = useSidebar();
  return (
    <Sidebar collapsible="icon" role="complementary" aria-label="Shetu sidebar">
      <SidebarHeader className="pt-4 pb-2">
        <SidebarMenu>
          <SidebarMenuItem>
            {/* A plain link, not a menu button: the menu's hover box does not belong on the logo. */}
            <Link
              href="/"
              onNavigate={() => setOpenMobile(false)}
              aria-label="Shetu overview"
              className="wordmark flex h-12 items-center gap-3 rounded-md px-2 text-lg font-semibold text-white group-data-[collapsible=icon]:size-8 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:p-0"
            >
              <ArchLogo onDark className="h-auto w-12 shrink-0 group-data-[collapsible=icon]:w-7" />
              <span className="whitespace-nowrap group-data-[collapsible=icon]:hidden">
                Shetu{" "}
                <span lang="bn" className="font-bangla text-rose">
                  সেতু
                </span>
              </span>
            </Link>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent role="navigation" aria-label="Workspace">
            <Suspense fallback={<Nav pathname={null} />}>
              <CurrentNav />
            </Suspense>
          </SidebarGroupContent>
        </SidebarGroup>
        <SidebarGroup className="mt-auto px-0 group-data-[collapsible=icon]:hidden">
          <Illustration name="bridge" className="mb-3 w-full" />
          <div className="px-4 py-2 text-[13px] leading-relaxed text-rail-text">
            <p className="mb-1 flex items-center gap-1.5 font-bold text-white">
              <ShieldCheck className="size-4 text-white" />
              How Shetu decides
            </p>
            AI proposes, rules check, people decide. Shetu never asks why someone is away and never ranks
            people.
            {!simulation && (
              <>
                <a
                  className="mt-2 block font-bold text-white underline underline-offset-4"
                  href="/tour?from=workspace"
                >
                  Take the guided tour →
                </a>
                <StartTour className="mt-2 block text-left font-semibold text-white underline underline-offset-4">
                  Practice on shared data
                </StartTour>
              </>
            )}
          </div>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter className="border-t border-sidebar-border bg-black/10">
        <SidebarMenu>
          <SidebarMenuItem>
            <AccountSwitcher />
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
