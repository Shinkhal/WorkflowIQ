"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";

import {
  ApiError,
  fetchJson,
  fetchSvgBlob,
  runPath,
  toApiError,
} from "@/lib/api";

interface QueryState<T> {
  path: string | null;
  data?: T;
  error?: ApiError;
  loading: boolean;
}

export interface QueryResult<T> {
  data: T | undefined;
  error: ApiError | undefined;
  isLoading: boolean;
  reload: () => void;
}

export function useAnalytics<T>(path: string | null): QueryResult<T> {
  const [nonce, setNonce] = useState(0);
  const [state, setState] = useState<QueryState<T>>({
    path: null,
    loading: false,
  });

  useEffect(() => {
    if (!path) {
      // Defer clearing so the effect body does not trigger a synchronous cascade.
      const timer = window.setTimeout(
        () => setState({ path: null, loading: false }),
        0,
      );
      return () => window.clearTimeout(timer);
    }

    const controller = new AbortController();
    const timer = window.setTimeout(
      () => setState({ path, loading: true }),
      0,
    );

    fetchJson<T>(path, controller.signal)
      .then((data) => {
        setState({ path, loading: false, data });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setState({ path, loading: false, error: toApiError(error) });
      });

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [path, nonce]);

  const reload = useCallback(() => setNonce((value) => value + 1), []);
  const isCurrent = state.path === path;

  return {
    data: isCurrent ? state.data : undefined,
    error: isCurrent ? state.error : undefined,
    isLoading: path !== null && (!isCurrent || state.loading),
    reload,
  };
}

interface VisualState {
  key: string | null;
  url?: string;
  error?: ApiError;
  loading: boolean;
}

export interface VisualResult {
  url: string | undefined;
  error: ApiError | undefined;
  isLoading: boolean;
  reload: () => void;
}

export function useSvgVisual(
  runId: string,
  visualId: string,
): VisualResult {
  const [nonce, setNonce] = useState(0);
  const key = `${runId}:${visualId}`;
  const [state, setState] = useState<VisualState>({
    key: null,
    loading: true,
  });

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | undefined;
    let cancelled = false;

    const timer = window.setTimeout(
      () => setState({ key, loading: true }),
      0,
    );

    fetchSvgBlob(
      runPath(runId, `/visuals/${encodeURIComponent(visualId)}`),
      controller.signal,
    )
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setState({ key, loading: false, url: objectUrl });
      })
      .catch((error: unknown) => {
        if (cancelled || controller.signal.aborted) return;
        setState({ key, loading: false, error: toApiError(error) });
      });

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [key, nonce, runId, visualId]);

  const reload = useCallback(() => setNonce((value) => value + 1), []);
  const isCurrent = state.key === key;

  return {
    url: isCurrent ? state.url : undefined,
    error: isCurrent ? state.error : undefined,
    isLoading: !isCurrent || state.loading,
    reload,
  };
}

export function useRunId(): string {
  const params = useParams<{ runId?: string | string[] }>();
  const raw = params?.runId;
  const value = Array.isArray(raw) ? raw[0] : raw;
  return value ? decodeURIComponent(value) : "";
}
