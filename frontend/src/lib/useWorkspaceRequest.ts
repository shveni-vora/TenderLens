import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";

export function requestError(error: unknown) {
  return error instanceof Error ? error.message : "The request could not be completed.";
}

export function useWorkspaceRequest<T>(load: (token: string, signal: AbortSignal) => Promise<T>) {
  const { authorized } = useAuth();
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState<{ data?: T; error?: string; pending: boolean }>({ pending: true });

  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ data: previous.data, pending: true }));
    void authorized((token) => load(token, controller.signal)).then(
      (data) => { if (!controller.signal.aborted) setState({ data, pending: false }); },
      (error: unknown) => { if (!controller.signal.aborted) setState({ error: requestError(error), pending: false }); },
    );
    return () => controller.abort();
  }, [authorized, load, revision]);

  return { ...state, refresh: () => setRevision((value) => value + 1) };
}
