"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { ServerStatus } from "@/components/server-status";
import { ApiError } from "@/lib/api/client";
import { PersonaProvider } from "@/lib/persona";

export function Providers({ children }: { children: React.ReactNode }) {
  // The tour has a separate query cache and no live identity, even for signed-in visitors.
  if (usePathname() === "/tour") return <>{children}</>;
  return <LiveProviders>{children}</LiveProviders>;
}

function LiveProviders({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 5_000,
            refetchOnWindowFocus: false,
            // Only reads are tried again by themselves, and not when the API refused them.
            retry: (tries, error) => !(error instanceof ApiError && error.status < 500) && tries < 2,
          },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <PersonaProvider>{children}</PersonaProvider>
      <ServerStatus />
    </QueryClientProvider>
  );
}
