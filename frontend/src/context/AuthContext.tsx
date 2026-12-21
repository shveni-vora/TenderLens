import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, ApiError, type Registration, type TokenResponse, type User } from "@/lib/api";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: Registration) => Promise<User>;
  logout: () => Promise<void>;
  authorized: <T>(request: (token: string) => Promise<T>) => Promise<T>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

async function withBrowserSessionLock<T>(callback: () => Promise<T>): Promise<T> {
  return navigator.locks ? await navigator.locks.request("tenderlens-session", callback) : callback();
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const session = useRef<TokenResponse | null>(null);
  const refreshFlight = useRef<Promise<TokenResponse> | null>(null);
  const generation = useRef(0);

  const update = useCallback((value: TokenResponse | null) => {
    session.current = value;
    setUser(value?.user ?? null);
  }, []);

  const refresh = useCallback(() => {
    if (refreshFlight.current) return refreshFlight.current;
    const expectedGeneration = generation.current;
    const expectedUser = session.current?.user.id;
    const flight = withBrowserSessionLock(async () => {
      if (generation.current !== expectedGeneration) throw new ApiError(401, "Session changed.");
      try {
        const result = await api.refresh();
        if (expectedUser && expectedUser !== result.user.id) {
          throw new ApiError(401, "Account changed. Sign in again.");
        }
        if (generation.current !== expectedGeneration) throw new ApiError(401, "Session changed.");
        update(result);
        return result;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401 && generation.current === expectedGeneration) {
          update(null);
        }
        throw error;
      }
    });
    refreshFlight.current = flight;
    const clear = () => {
      if (refreshFlight.current === flight) refreshFlight.current = null;
    };
    void flight.then(clear, clear);
    return flight;
  }, [update]);

  useEffect(() => {
    let active = true;
    try {
      localStorage.removeItem("tenderlens_access_token");
    } catch {
      // Storage may be disabled. New sessions do not depend on it.
    }
    void refresh().catch(() => undefined).finally(() => {
      if (active) setIsLoading(false);
    });
    return () => { active = false; };
  }, [refresh]);

  async function authenticate(request: () => Promise<TokenResponse>) {
    return withBrowserSessionLock(async () => {
      const result = await request();
      generation.current += 1;
      update(result);
      return result.user;
    });
  }

  async function logout() {
    await withBrowserSessionLock(async () => {
      await api.logout(session.current?.access_token);
      generation.current += 1;
      update(null);
    });
  }

  const authorized = useCallback(async <T,>(request: (token: string) => Promise<T>): Promise<T> => {
    const current = session.current;
    const expectedGeneration = generation.current;
    if (!current) throw new ApiError(401, "Sign in to continue.");
    try {
      return await request(current.access_token);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401 || generation.current !== expectedGeneration) throw error;
      const latest = session.current;
      if (!latest) throw error;
      const renewed = latest.access_token === current.access_token ? await refresh() : latest;
      if (generation.current !== expectedGeneration || renewed.user.id !== current.user.id) throw error;
      return request(renewed.access_token);
    }
  }, [refresh]);

  return (
    <AuthContext.Provider value={{
      user, isLoading, authorized, logout,
      login: (email, password) => authenticate(() => api.login(email, password)),
      register: (payload) => authenticate(() => api.register(payload)),
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
