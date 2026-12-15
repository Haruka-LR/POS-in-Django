'use client';

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import {
  apiRequest,
  clearTokens,
  getAccessToken,
  getRefreshToken,
  getSucursalId,
  setSucursalId as persistSucursalId,
  setTokens,
} from './api';
import {
  listarColaVentasOffline,
  sincronizarCatalogoOffline,
  sincronizarColaVentas,
} from './offline-db';
import type { PaginatedResponse, Sucursal, Usuario } from './types';

interface AuthContextValue {
  usuario: Usuario | null;
  cargando: boolean;
  sucursalId: number | null;
  sucursales: Sucursal[];
  online: boolean;
  ventasOfflinePendientes: number;
  sincronizando: boolean;
  login: (username: string, password: string) => Promise<Usuario>;
  logout: () => Promise<void>;
  cambiarSucursal: (id: number) => Promise<void>;
  puede: (permiso: string) => boolean;
  puedeAlguno: (permisos: string[]) => boolean;
  refrescarPerfil: () => Promise<void>;
  sincronizarAhora: () => Promise<{ sincronizadas: number; errores: number }>;
  refrescarConteoOffline: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [cargando, setCargando] = useState(true);
  const [sucursalId, setSucursalIdState] = useState<number | null>(null);
  const [sucursales, setSucursales] = useState<Sucursal[]>([]);
  const [online, setOnline] = useState(true);
  const [ventasOfflinePendientes, setVentasOfflinePendientes] = useState(0);
  const [sincronizando, setSincronizando] = useState(false);

  const refrescarConteoOffline = useCallback(async () => {
    const cola = await listarColaVentasOffline();
    setVentasOfflinePendientes(cola.length);
  }, []);

  const cargarSucursales = useCallback(async (user: Usuario) => {
    try {
      const resp = await apiRequest<PaginatedResponse<Sucursal>>('/negocios/sucursales/?activo=true');
      setSucursales(resp.results);
      const guardada = getSucursalId();
      const elegida =
        (guardada && resp.results.some((s) => s.id === guardada) ? guardada : null) ||
        user.sucursal_predeterminada ||
        resp.results[0]?.id ||
        null;
      setSucursalIdState(elegida);
      persistSucursalId(elegida);
      return elegida;
    } catch {
      const fallback = getSucursalId() || user.sucursal_predeterminada || null;
      setSucursalIdState(fallback);
      persistSucursalId(fallback);
      return fallback;
    }
  }, []);

  const refrescarPerfil = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUsuario(null);
      setCargando(false);
      return;
    }
    try {
      const me = await apiRequest<Usuario>('/auth/me/');
      setUsuario(me);
      const sucId = await cargarSucursales(me);
      if (navigator.onLine) {
        sincronizarCatalogoOffline(sucId).catch(() => undefined);
      }
    } catch {
      clearTokens();
      setUsuario(null);
    } finally {
      setCargando(false);
    }
  }, [cargarSucursales]);

  const sincronizarAhora = useCallback(async () => {
    setSincronizando(true);
    try {
      const res = await sincronizarColaVentas();
      await sincronizarCatalogoOffline(sucursalId).catch(() => undefined);
      await refrescarConteoOffline();
      return res;
    } finally {
      setSincronizando(false);
    }
  }, [refrescarConteoOffline, sucursalId]);

  useEffect(() => {
    setOnline(typeof navigator !== 'undefined' ? navigator.onLine : true);
    refrescarPerfil();
    refrescarConteoOffline();

    const onOnline = () => {
      setOnline(true);
      if (getAccessToken()) {
        sincronizarColaVentas()
          .then(() => refrescarConteoOffline())
          .catch(() => undefined);
      }
    };
    const onOffline = () => setOnline(false);

    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [refrescarConteoOffline, refrescarPerfil]);

  const login = useCallback(
    async (username: string, password: string) => {
      const data = await apiRequest<{
        access: string;
        refresh: string;
        usuario: Usuario;
      }>('/auth/login/', {
        method: 'POST',
        skipAuth: true,
        body: JSON.stringify({ username, password }),
      });
      setTokens(data.access, data.refresh);
      setUsuario(data.usuario);
      const sucId = await cargarSucursales(data.usuario);
      sincronizarCatalogoOffline(sucId, true).catch(() => undefined);
      await refrescarConteoOffline();
      return data.usuario;
    },
    [cargarSucursales, refrescarConteoOffline]
  );

  const logout = useCallback(async () => {
    const refresh = getRefreshToken();
    if (refresh) {
      await apiRequest('/auth/logout/', {
        method: 'POST',
        body: JSON.stringify({ refresh }),
      }).catch(() => undefined);
    }
    clearTokens();
    persistSucursalId(null);
    setUsuario(null);
    setSucursalIdState(null);
    setSucursales([]);
  }, []);

  const cambiarSucursal = useCallback(async (id: number) => {
    persistSucursalId(id);
    setSucursalIdState(id);
    const me = await apiRequest<Usuario>('/auth/me/');
    setUsuario(me);
    sincronizarCatalogoOffline(id, true).catch(() => undefined);
  }, []);

  const permisosSet = useMemo(() => new Set(usuario?.permisos ?? []), [usuario]);

  const puede = useCallback((permiso: string) => permisosSet.has(permiso), [permisosSet]);

  const puedeAlguno = useCallback(
    (permisos: string[]) => permisos.some((p) => permisosSet.has(p)),
    [permisosSet]
  );

  const value: AuthContextValue = {
    usuario,
    cargando,
    sucursalId,
    sucursales,
    online,
    ventasOfflinePendientes,
    sincronizando,
    login,
    logout,
    cambiarSucursal,
    puede,
    puedeAlguno,
    refrescarPerfil,
    sincronizarAhora,
    refrescarConteoOffline,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth debe usarse dentro de AuthProvider.');
  return ctx;
}
