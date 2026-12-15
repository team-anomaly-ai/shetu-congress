"use client";

import { useCallback, useEffect, useState } from "react";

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

// Something outside the box (the guided tour) can put words in it.
const FILLED = "shetu:draft-filled";

/** Put words in an input that keeps a draft, whether or not it is on the screen now. */
export function fillDraft(key: string, text: string) {
  try {
    window.sessionStorage.setItem(PREFIX + key, text);
  } catch {
    /* storage blocked: the words stay where they were */
  }
  window.dispatchEvent(new CustomEvent(FILLED, { detail: key }));
}

export function useDraft(key: string): [string, (value: string) => void] {
  const [value, setValue] = useState(() => load(key));
  useEffect(() => {
    const on = (e: Event) => {
      if ((e as CustomEvent<string>).detail === key) setValue(load(key));
    };
    window.addEventListener(FILLED, on);
    return () => window.removeEventListener(FILLED, on);
  }, [key]);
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
