'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { KeyRound, Plus, Shield, Trash2, X } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type { PaginatedResponse, Permiso, PermisoOverride, Rol, Usuario } from '@/lib/types';

export default function UsuariosRBACPage() {
  const { sucursales, puede } = useAuth();
  const [tab, setTab] = useState<'usuarios' | 'roles'>('usuarios');
  const [usuarios, setUsuarios] = useState<Usuario[]>([]);
  const [roles, setRoles] = useState<Rol[]>([]);
  const [permisos, setPermisos] = useState<Permiso[]>([]);
  const [mensaje, setMensaje] = useState('');

  // Modal nuevo usuario
  const [modalUsuario, setModalUsuario] = useState(false);
  const [userForm, setUserForm] = useState({
    username: '',
    first_name: '',
    last_name: '',
    email: '',
    password: '',
    pin: '',
    rol: 'cajero',
    rol_rbac: '',
  });

  // Modal overrides por usuario/sucursal
  const [usuarioOverrides, setUsuarioOverrides] = useState<Usuario | null>(null);
  const [overridesList, setOverridesList] = useState<PermisoOverride[]>([]);
  const [ovForm, setOvForm] = useState({
    permiso_codigo: '',
    tipo: 'permitir' as 'permitir' | 'denegar',
    sucursal: '',
  });

  // Modal nuevo rol personalizado
  const [modalRol, setModalRol] = useState(false);
  const [rolForm, setRolForm] = useState({
    nombre: '',
    codigo: '',
    descripcion: '',
    permisos_codigos: [] as string[],
  });

  const cargar = useCallback(async () => {
    const [uResp, rResp, pResp] = await Promise.all([
      puede('usuarios.ver')
        ? apiRequest<PaginatedResponse<Usuario>>('/usuarios/').catch(() => ({ results: [] }))
        : Promise.resolve({ results: [] }),
      puede('roles.ver')
        ? apiRequest<PaginatedResponse<Rol>>('/roles/').catch(() => ({ results: [] }))
        : Promise.resolve({ results: [] }),
      puede('roles.ver')
        ? apiRequest<Permiso[]>('/permisos/').catch(() => [])
        : Promise.resolve([]),
    ]);
    setUsuarios(uResp.results);
    setRoles(rResp.results);
    setPermisos(pResp);
  }, [puede]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const permisosPorModulo = useMemo(() => {
    const map: Record<string, Permiso[]> = {};
    for (const p of permisos) {
      if (!map[p.modulo]) map[p.modulo] = [];
      map[p.modulo].push(p);
    }
    return map;
  }, [permisos]);

  const crearUsuario = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/usuarios/', {
        method: 'POST',
        body: JSON.stringify({
          ...userForm,
          rol_rbac: userForm.rol_rbac ? Number(userForm.rol_rbac) : null,
        }),
      });
      setModalUsuario(false);
      setUserForm({
        username: '',
        first_name: '',
        last_name: '',
        email: '',
        password: '',
        pin: '',
        rol: 'cajero',
        rol_rbac: '',
      });
      setMensaje('Usuario creado.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al crear usuario.');
    }
  };

  const abrirOverrides = async (u: Usuario) => {
    setUsuarioOverrides(u);
    const list = await apiRequest<PermisoOverride[]>(`/usuarios/${u.id}/overrides/`);
    setOverridesList(list);
    setOvForm({ permiso_codigo: permisos[0]?.codigo ?? '', tipo: 'permitir', sucursal: '' });
  };

  const agregarOverride = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!usuarioOverrides) return;
    await apiRequest(`/usuarios/${usuarioOverrides.id}/overrides/`, {
      method: 'POST',
      body: JSON.stringify({
        permiso_codigo: ovForm.permiso_codigo,
        tipo: ovForm.tipo,
        sucursal: ovForm.sucursal ? Number(ovForm.sucursal) : null,
      }),
    });
    const list = await apiRequest<PermisoOverride[]>(`/usuarios/${usuarioOverrides.id}/overrides/`);
    setOverridesList(list);
    setMensaje('Override de permiso guardado.');
    cargar();
  };

  const eliminarOverride = async (overrideId: number) => {
    if (!usuarioOverrides) return;
    await apiRequest(`/usuarios/${usuarioOverrides.id}/overrides/${overrideId}/`, {
      method: 'DELETE',
    });
    setOverridesList((prev) => prev.filter((o) => o.id !== overrideId));
    cargar();
  };

  const crearRol = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/roles/', {
        method: 'POST',
        body: JSON.stringify(rolForm),
      });
      setModalRol(false);
      setRolForm({ nombre: '', codigo: '', descripcion: '', permisos_codigos: [] });
      setMensaje('Rol personalizado creado.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al crear rol.');
    }
  };

  const togglePermisoRolForm = (codigo: string) => {
    setRolForm((prev) => ({
      ...prev,
      permisos_codigos: prev.permisos_codigos.includes(codigo)
        ? prev.permisos_codigos.filter((c) => c !== codigo)
        : [...prev.permisos_codigos, codigo],
    }));
  };

  return (
    <AppShell title="Usuarios, Roles y Permisos RBAC">
      {mensaje && (
        <div className="mb-4 flex items-center justify-between rounded-xl bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800 ring-1 ring-indigo-200">
          <span>{mensaje}</span>
          <button onClick={() => setMensaje('')}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          <button
            onClick={() => setTab('usuarios')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'usuarios'
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            Usuarios ({usuarios.length})
          </button>
          <button
            onClick={() => setTab('roles')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'roles'
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            Roles y Matriz RBAC ({roles.length})
          </button>
        </div>

        {tab === 'usuarios' && puede('usuarios.crear') && (
          <button
            onClick={() => setModalUsuario(true)}
            className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
          >
            <Plus className="h-4 w-4" /> Nuevo Usuario
          </button>
        )}
        {tab === 'roles' && puede('roles.crear') && (
          <button
            onClick={() => setModalRol(true)}
            className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
          >
            <Plus className="h-4 w-4" /> Nuevo Rol Personalizado
          </button>
        )}
      </div>

      {tab === 'usuarios' ? (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Usuario</th>
                <th className="px-4 py-3">Rol RBAC</th>
                <th className="px-4 py-3">PIN Supervisor</th>
                <th className="px-4 py-3">Permisos efectivos</th>
                <th className="px-4 py-3 text-right">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {usuarios.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <p className="font-bold text-slate-900">{u.nombre_completo}</p>
                    <p className="text-[11px] text-slate-400">@{u.username}</p>
                  </td>
                  <td className="px-4 py-3 font-semibold text-indigo-700">
                    {u.rol_rbac_nombre || u.rol}
                  </td>
                  <td className="px-4 py-3">
                    {u.tiene_pin ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                        <KeyRound className="h-3 w-3" /> Configurado
                      </span>
                    ) : (
                      <span className="text-slate-400">Sin PIN</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{u.permisos.length} permisos</td>
                  <td className="px-4 py-3 text-right">
                    {puede('usuarios.editar') && (
                      <button
                        onClick={() => abrirOverrides(u)}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-3 py-1 font-semibold text-indigo-700 hover:bg-indigo-100"
                      >
                        <Shield className="h-3.5 w-3.5" /> Overrides
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {roles.map((r) => (
            <div key={r.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-2 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{r.nombre}</h3>
                  <p className="font-mono text-[11px] text-slate-400">{r.codigo}</p>
                </div>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                  {r.permisos_codigos.length} permisos
                </span>
              </div>
              <p className="mb-3 text-xs text-slate-500">{r.descripcion}</p>
              <div className="flex flex-wrap gap-1">
                {r.permisos_codigos.slice(0, 14).map((p) => (
                  <span
                    key={p}
                    className="rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[10px] text-indigo-700"
                  >
                    {p}
                  </span>
                ))}
                {r.permisos_codigos.length > 14 && (
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500">
                    +{r.permisos_codigos.length - 14} más
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal Nuevo Usuario */}
      {modalUsuario && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={crearUsuario} className="w-full max-w-md space-y-3 rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Nuevo Usuario</h3>
            <input
              type="text"
              required
              placeholder="Username *"
              value={userForm.username}
              onChange={(e) => setUserForm({ ...userForm, username: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                placeholder="Nombre"
                value={userForm.first_name}
                onChange={(e) => setUserForm({ ...userForm, first_name: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Apellidos"
                value={userForm.last_name}
                onChange={(e) => setUserForm({ ...userForm, last_name: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="password"
                required
                minLength={6}
                placeholder="Contraseña *"
                value={userForm.password}
                onChange={(e) => setUserForm({ ...userForm, password: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="password"
                placeholder="PIN supervisor (4-8 díg.)"
                value={userForm.pin}
                onChange={(e) => setUserForm({ ...userForm, pin: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <select
              required
              value={userForm.rol_rbac}
              onChange={(e) => setUserForm({ ...userForm, rol_rbac: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Selecciona Rol RBAC *</option>
              {roles.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.nombre}
                </option>
              ))}
            </select>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalUsuario(false)} className="px-4 py-2 text-xs">
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white"
              >
                Crear Usuario
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Overrides Granulares */}
      {usuarioOverrides && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Permisos Override — @{usuarioOverrides.username}
                </h3>
                <p className="text-xs text-slate-500">
                  Permite o deniega permisos específicos encima de su rol base (global o por sucursal).
                </p>
              </div>
              <button onClick={() => setUsuarioOverrides(null)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>

            <form onSubmit={agregarOverride} className="mb-4 grid gap-2 sm:grid-cols-3">
              <select
                required
                value={ovForm.permiso_codigo}
                onChange={(e) => setOvForm({ ...ovForm, permiso_codigo: e.target.value })}
                className="rounded-xl border border-slate-300 px-2.5 py-2 font-mono text-xs sm:col-span-2"
              >
                {permisos.map((p) => (
                  <option key={p.id} value={p.codigo}>
                    {p.codigo} — {p.nombre}
                  </option>
                ))}
              </select>
              <select
                value={ovForm.tipo}
                onChange={(e) =>
                  setOvForm({ ...ovForm, tipo: e.target.value as 'permitir' | 'denegar' })
                }
                className="rounded-xl border border-slate-300 px-2.5 py-2 text-xs font-semibold"
              >
                <option value="permitir">Permitir (+)</option>
                <option value="denegar">Denegar (-)</option>
              </select>
              <select
                value={ovForm.sucursal}
                onChange={(e) => setOvForm({ ...ovForm, sucursal: e.target.value })}
                className="rounded-xl border border-slate-300 px-2.5 py-2 text-xs sm:col-span-2"
              >
                <option value="">Todas las sucursales (global)</option>
                {sucursales.map((s) => (
                  <option key={s.id} value={s.id}>
                    Solo en {s.nombre} ({s.codigo})
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-3 py-2 text-xs font-semibold text-white"
              >
                Aplicar
              </button>
            </form>

            <div className="max-h-56 space-y-1.5 overflow-y-auto">
              {overridesList.length === 0 ? (
                <p className="py-4 text-center text-xs text-slate-400">
                  Sin overrides asignados (usa únicamente su rol base).
                </p>
              ) : (
                overridesList.map((ov) => (
                  <div
                    key={ov.id}
                    className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs"
                  >
                    <div>
                      <span
                        className={`mr-2 rounded px-1.5 py-0.5 font-bold uppercase ${
                          ov.tipo === 'permitir'
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-rose-100 text-rose-700'
                        }`}
                      >
                        {ov.tipo}
                      </span>
                      <span className="font-mono font-semibold text-slate-800">
                        {ov.permiso_codigo}
                      </span>
                    </div>
                    <button
                      onClick={() => eliminarOverride(ov.id)}
                      className="text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Modal Nuevo Rol */}
      {modalRol && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form
            onSubmit={crearRol}
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"
          >
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Crear Rol Personalizado</h3>
              <button type="button" onClick={() => setModalRol(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <div className="mb-4 grid gap-3 sm:grid-cols-2">
              <input
                type="text"
                required
                placeholder="Nombre (ej. Cajero Senior)"
                value={rolForm.nombre}
                onChange={(e) => setRolForm({ ...rolForm, nombre: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Código (ej. cajero_senior)"
                value={rolForm.codigo}
                onChange={(e) => setRolForm({ ...rolForm, codigo: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </div>

            <div className="space-y-4">
              {Object.entries(permisosPorModulo).map(([modulo, lista]) => (
                <div key={modulo} className="rounded-xl border border-slate-200 p-3">
                  <p className="mb-2 text-xs font-bold uppercase text-slate-500">{modulo}</p>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {lista.map((p) => (
                      <label key={p.id} className="flex items-center gap-2 text-xs text-slate-700">
                        <input
                          type="checkbox"
                          checked={rolForm.permisos_codigos.includes(p.codigo)}
                          onChange={() => togglePermisoRolForm(p.codigo)}
                        />
                        <span>
                          <strong>{p.nombre}</strong>{' '}
                          <span className="font-mono text-[10px] text-slate-400">({p.codigo})</span>
                        </span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button type="button" onClick={() => setModalRol(false)} className="px-4 py-2 text-xs">
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white"
              >
                Guardar Rol
              </button>
            </div>
          </form>
        </div>
      )}
    </AppShell>
  );
}
