import { useEffect, useState } from "react";
import type { WxtStorageItem } from "wxt/utils/storage";

/** Current value of a storage item, kept in sync with changes from any context. */
export function useStorageItem<T>(item: WxtStorageItem<T, Record<string, unknown>>): {
  value: T;
  loaded: boolean;
} {
  const [state, setState] = useState<{ value: T; loaded: boolean }>({
    value: item.fallback,
    loaded: false,
  });

  useEffect(() => {
    let active = true;
    void item.getValue().then((value) => active && setState({ value, loaded: true }));
    const unwatch = item.watch((value) => setState({ value, loaded: true }));
    return () => {
      active = false;
      unwatch();
    };
  }, [item]);

  return state;
}
