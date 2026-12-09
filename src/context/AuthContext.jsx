import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  fetchAuthenticatedAdmin,
  loginAdministrator,
  logoutAdministrator
} from '../services/authService.js';

const AuthContext = createContext({
  status: 'checking',
  user: null,
  session: null,
  isAuthenticated: false,
  verifySession: async () => null,
  login: async () => null,
  logout: async () => {}
});

export function AuthProvider({ children }) {
  const [status, setStatus] = useState('checking');
  const [user, setUser] = useState(null);
  const [session, setSession] = useState(null);

  const verifySession = useCallback(async ({ silent = false } = {}) => {
    if (!silent) {
      setStatus('checking');
    }
    const verified = await fetchAuthenticatedAdmin();
    if (verified?.user) {
      setUser(verified.user);
      setSession(verified.session);
      setStatus('authenticated');
      return verified.user;
    }
    setUser(null);
    setSession(null);
    setStatus('unauthenticated');
    return null;
  }, []);

  useEffect(() => {
    verifySession();
  }, [verifySession]);

  const login = useCallback(async (credentials) => {
    const result = await loginAdministrator(credentials);
    setUser(result.user);
    setSession(result.session);
    setStatus('authenticated');
    return result.user;
  }, []);

  const logout = useCallback(async () => {
    await logoutAdministrator();
    setUser(null);
    setSession(null);
    setStatus('unauthenticated');
  }, []);

  return (
    <AuthContext.Provider
      value={{
        status,
        user,
        session,
        isAuthenticated: status === 'authenticated' && Boolean(user),
        verifySession,
        login,
        logout
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
