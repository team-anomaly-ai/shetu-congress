"use client";

import clsx from "clsx";
import { ChevronDownIcon } from "lucide-react";
import { useId, useState } from "react";

import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { Person } from "@/lib/api/client";

import { Avatar } from "./shared";

const NONE = "__none__";

/** People grouped by team, teams and names in alphabetical order, so a manager finds a team first and then the
 *  person. AI NOTE: this only orders the list; it never ranks people (product rule 2). */
function byTeam(people: Person[]): [string, Person[]][] {
  const teams = new Map<string, Person[]>();
  for (const p of people) teams.set(p.team, [...(teams.get(p.team) ?? []), p]);
  return [...teams.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([team, members]) => [team, members.sort((a, b) => a.name.localeCompare(b.name))]);
}

function Hours({ h }: { h?: { used: number; cap?: number } }) {
  if (h?.cap === undefined) return null;
  return (
    <span
      className={clsx("text-2xs tabular-nums", h.used > h.cap ? "text-crimson-ink" : "text-muted-foreground")}
    >
      {h.used}/{h.cap} h
    </span>
  );
}

/** Choose who holds a duty. Styled menu with avatars, grouped by team; "No owner" leaves the duty uncovered.
 *  With `searchable`, the menu has a search box (for longer lists, such as choosing who goes on leave). */
export function PersonSelect({
  value,
  people,
  onChange,
  label,
  invalid,
  hours,
  compact = false,
  emptyLabel = "No owner",
  searchable = false,
}: {
  value: string | null;
  people: Person[];
  onChange: (id: string | null) => void;
  label: string;
  invalid?: boolean;
  hours?: Map<string, { used: number; cap?: number }>;
  compact?: boolean;
  emptyLabel?: string;
  searchable?: boolean;
}) {
  const groups = byTeam(people);
  // One team needs no heading.
  const grouped = groups.length > 1;

  if (searchable) {
    return <SearchablePersonSelect {...{ value, onChange, label, invalid, emptyLabel, groups, grouped }} />;
  }

  return (
    <Select value={value ?? NONE} onValueChange={(v) => onChange(v === NONE ? null : v)}>
      <SelectTrigger
        aria-label={label}
        size="sm"
        className={clsx(
          compact
            ? "ml-auto w-auto border-transparent bg-transparent px-1 text-[13px] font-semibold text-crimson-ink underline underline-offset-4"
            : "w-48 bg-card text-[13px] font-medium",
          invalid && "border-crimson text-crimson-ink ring-1 ring-crimson/20",
        )}
      >
        {compact ? <SelectValue>Reassign</SelectValue> : <SelectValue placeholder={emptyLabel} />}
      </SelectTrigger>
      <SelectContent align="start" className="min-w-60">
        <SelectItem value={NONE} className="text-muted-foreground">
          {emptyLabel}
        </SelectItem>
        {groups.map(([team, members]) => (
          <SelectGroup key={team}>
            {grouped && <SelectLabel>{team}</SelectLabel>}
            {members.map((p) => (
              <SelectItem key={p.id} value={p.id}>
                <span className="flex w-full items-center gap-2">
                  <Avatar name={p.name} size="sm" />
                  <span className="flex-1">{p.name}</span>
                  <Hours h={hours?.get(p.id)} />
                </span>
              </SelectItem>
            ))}
          </SelectGroup>
        ))}
      </SelectContent>
    </Select>
  );
}

function SearchablePersonSelect({
  value,
  onChange,
  label,
  invalid,
  emptyLabel,
  groups,
  grouped,
}: {
  value: string | null;
  onChange: (id: string | null) => void;
  label: string;
  invalid?: boolean;
  emptyLabel: string;
  groups: [string, Person[]][];
  grouped: boolean;
}) {
  const [open, setOpen] = useState(false);
  const listId = useId();
  const chosen = groups.flatMap(([, m]) => m).find((p) => p.id === value);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-label={label}
          className={clsx(
            "flex items-center justify-between gap-1.5 rounded-lg border border-input bg-card py-2 pr-2 pl-2.5 text-[13px] font-medium whitespace-nowrap transition-colors outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50",
            !chosen && "text-muted-foreground",
            invalid && "border-crimson text-crimson-ink ring-1 ring-crimson/20",
          )}
        >
          {chosen ? (
            <span className="flex min-w-0 items-center gap-2">
              <Avatar name={chosen.name} size="sm" />
              <span className="truncate">{chosen.name}</span>
            </span>
          ) : (
            emptyLabel
          )}
          <ChevronDownIcon className="size-4 shrink-0 text-muted-foreground" />
        </button>
      </PopoverTrigger>
      <PopoverContent id={listId} align="start" className="w-(--radix-popover-trigger-width) min-w-60 p-0">
        <Command>
          <CommandInput placeholder="Search by name, job or team" aria-label="Search people" />
          <CommandList className="max-h-72">
            <CommandEmpty>No one by that name.</CommandEmpty>
            {groups.map(([team, members]) => (
              <CommandGroup key={team} heading={grouped ? team : undefined}>
                {members.map((p) => (
                  <CommandItem
                    key={p.id}
                    value={`${p.name} ${p.job_title} ${p.team} ${p.id}`}
                    onSelect={() => {
                      onChange(p.id);
                      setOpen(false);
                    }}
                    data-checked={p.id === value}
                    className="gap-2.5"
                  >
                    <Avatar name={p.name} size="sm" />
                    <span className="grid min-w-0 flex-1 leading-tight">
                      <span className="truncate text-[13px] font-medium">{p.name}</span>
                      <span className="truncate text-2xs text-muted-foreground">{p.job_title}</span>
                    </span>
                  </CommandItem>
                ))}
              </CommandGroup>
            ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
