'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import {
  BarChart3,
  Boxes,
  Building2,
  ClipboardList,
  LogOut,
  Menu,
  Package,
  Receipt,
  RefreshCw,
  Settings,
  Shield,
  ShoppingCart,
  Store,
  Users,
  Wallet,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { useAuth } from '@/lib/auth-context';
import { DeveloperCredit } from './DeveloperCredit';

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permisos: string[];
}

const NAV_ITEMS: NavItem[] = [
  { href: '/pos', label: 'Caja POS', icon: ShoppingCart, permisos: ['ventas.crear'] },
  { href: '/dashboard', label: 'Dashboard', icon: BarChart3, permisos: ['reportes.ver_dashboard'] },
  { href: '/catalogo', label: 'Catálogo', icon: Package, permisos: ['productos.ver'] },
  {
    href: '/inventario',
    label: 'Inventario y Compras',
    icon: Boxes,
    permisos: ['inventario.ver', 'inventario.ver_kardex', 'compras.ver', 'proveedores.ver'],
  },
  { href: '/clientes', label: 'Clientes y Fiado', icon: Users, permisos: ['clientes.ver'] },
  {
    href: '/caja',
    label: 'Cortes de Caja',
    icon: Wallet,
    permisos: ['caja.abrir_turno', 'caja.ver_arqueos'],
  },
  { href: '/ventas', label: 'Ventas y Devoluciones', icon: Receipt, permisos: ['ventas.ver'] },
  {
    href: '/usuarios',
    label: 'Usuarios y RBAC',
    icon: Shield,
    permisos: ['usuarios.ver', 'roles.ver'],
  },
  {
    href: '/configuracion',
    label: 'Negocio y Ticket',
    icon: Settings,
    permisos: ['configuracion.ver', 'sucursales.ver'],
  },
];

export function AppShell({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  const {
    usuario,
    cargando,
    sucursalId,
    sucursales,
    online,
    ventasOfflinePendientes,
    sincronizando,
    puedeAlguno,
    cambiarSucursal,
    sincronizarAhora,
    logout,
  } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [menuMovil, setMenuMovil] = useState(false);

  useEffect(() => {
    if (!cargando && !usuario) {
      router.replace('/login');
    }
  }, [cargando, router, usuario]);

  if (cargando || !usuario) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 text-slate-500">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
          <span className="text-sm">Verificando sesión...</span>
        </div>
      </div>
    );
  }

  const navVisible = NAV_ITEMS.filter((item) => puedeAlguno(item.permisos));

  const handleLogout = async () => {
    await logout();
    router.replace('/login');
  };

  return (
    <div className="flex min-h-screen bg-slate-100">
      {/* Sidebar Desktop */}
      <aside className="hidden w-64 shrink-0 flex-col bg-slate-900 text-slate-200 lg:flex">
        <div className="flex h-16 items-center gap-3 border-b border-slate-800 px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
            <Store className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-white">
              {usuario.tenant_nombre || 'POS Comercial'}
            </p>
            <p className="truncate text-xs text-slate-400">
              {usuario.rol_rbac_nombre || usuario.rol}
            </p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {navVisible.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4">
          <div className="mb-3 flex items-center justify-between text-xs text-slate-400">
            <span className="truncate font-medium text-slate-200">{usuario.nombre_completo}</span>
            <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] uppercase">
              {usuario.rol}
            </span>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-slate-800 px-3 py-2 text-xs font-medium text-slate-300 transition hover:bg-rose-600 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
            Cerrar sesión
          </button>
          <DeveloperCredit variant="sidebar" />
        </div>
      </aside>

      {/* Drawer Móvil */}
      {menuMovil && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMenuMovil(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-slate-900 text-slate-200">
            <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
              <span className="font-bold text-white">{usuario.tenant_nombre || 'POS'}</span>
              <button onClick={() => setMenuMovil(false)} className="text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {navVisible.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMenuMovil(false)}
                    className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                      active ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-slate-800'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
            <div className="border-t border-slate-800 p-3">
              <button
                onClick={handleLogout}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-slate-800 px-3 py-2 text-xs text-slate-300"
              >
                <LogOut className="h-3.5 w-3.5" />
                Cerrar sesión
              </button>
              <DeveloperCredit variant="sidebar" />
            </div>
          </aside>
        </div>
      )}

      {/* Contenido Principal */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 shadow-xs lg:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMenuMovil(true)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Abrir menú"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-lg font-bold text-slate-900">{title}</h1>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Selector de sucursal */}
            {sucursales.length > 0 && (
              <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs">
                <Building2 className="h-3.5 w-3.5 text-slate-500" />
                <select
                  value={sucursalId ?? ''}
                  onChange={(e) => cambiarSucursal(Number(e.target.value))}
                  className="bg-transparent font-medium text-slate-700 outline-none"
                >
                  {sucursales.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.nombre} ({s.codigo})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Estado Online / Offline + Cola */}
            <div
              className={`flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-xs font-medium ${
                online
                  ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                  : 'bg-amber-50 text-amber-800 ring-1 ring-amber-300'
              }`}
            >
              {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">{online ? 'En línea' : 'Sin internet'}</span>
            </div>

            {ventasOfflinePendientes > 0 && (
              <button
                onClick={() => sincronizarAhora()}
                disabled={!online || sincronizando}
                className="flex items-center gap-1.5 rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-amber-600 disabled:opacity-50"
                title="Sincronizar ventas guardadas sin conexión"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${sincronizando ? 'animate-spin' : ''}`} />
                <span>{ventasOfflinePendientes} offline</span>
              </button>
            )}

            <Link
              href="/pos"
              className="hidden items-center gap-1.5 rounded-xl bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 md:flex"
            >
              <ClipboardList className="h-3.5 w-3.5" />
              Ir a Caja
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
