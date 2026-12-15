"use client";

import { useCallback, useState } from "react";

// Words typed but not yet sent survive a reload or a dropped connection. They stay in this tab only
// and are removed on sign-out.
const PREFIX = "shetu.draft.";

function load(key: string): string {
  try {
    return window.sessionStorage.getItem(PREFIX + key) ?? "";
  } catch {
    return "";
  }
}

export function useDraft(key: string): [string, (value: string) => void] {
  const [value, setValue] = useState(() => load(key));
  const set = useCallback(
    (next: string) => {
      setValue(next);
      try {
        if (next) window.sessionStorage.setItem(PREFIX + key, next);
        else window.sessionStorage.removeItem(PREFIX + key);
      } catch {
        /* storage blocked: the words stay on screen */
      }
    },
    [key],
  );
  return [value, set];
}

export function clearDrafts() {
  try {
    Object.keys(window.sessionStorage)
      .filter((k) => k.startsWith(PREFIX))
      .forEach((k) => window.sessionStorage.removeItem(k));
  } catch {
    /* storage blocked: nothing was kept */
  }
}
