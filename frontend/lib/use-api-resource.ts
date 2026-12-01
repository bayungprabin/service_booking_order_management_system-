"use client";

import { useEffect, useState } from "react";

type Resource<T> =
  | { key: string; data: T }
  | { key: string; error: string };

export function useApiResource<T>(
  key: string,
  load: () => Promise<T>,
): { data: T | null; error: string | null; loading: boolean } {
  const [resource, setResource] = useState<Resource<T> | null>(null);

  useEffect(() => {
    let active = true;
    load()
      .then((data) => {
        if (active) setResource({ key, data });
      })
      .catch((cause: unknown) => {
        if (!active) return;
        const message =
          cause instanceof Error
            ? cause.message
            : "The request could not be completed. Try again.";
        setResource({ key, error: message });
      });

    return () => {
      active = false;
    };
  }, [key, load]);

  const current = resource?.key === key ? resource : null;
  return {
    data: current && "data" in current ? current.data : null,
    error: current && "error" in current ? current.error : null,
    loading: current === null,
  };
}
