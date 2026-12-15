'use client';

import { useCallback, useEffect, useState } from 'react';
import { Building2, Plus, Save, X } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type { Caja, PaginatedResponse, Sucursal, Tenant } from '@/lib/types';

export default function ConfiguracionPage() {
  const { sucursalId, puede } = useAuth();
  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [sucursales, setSucursales] = useState<Sucursal[]>([]);
  const [cajas, setCajas] = useState<Caja[]>([]);
  const [mensaje, setMensaje] = useState('');

  const [nuevaSuc, setNuevaSuc] = useState({ nombre: '', codigo: '', direccion: '', telefono: '' });
  const [nuevaCaja, setNuevaCaja] = useState({ nombre: '', codigo: '' });

  const cargar = useCallback(async () => {
    const [tResp, sResp, cResp] = await Promise.all([
      apiRequest<PaginatedResponse<Tenant>>('/negocios/tenants/').catch(() => ({ results: [] })),
      apiRequest<PaginatedResponse<Sucursal>>('/negocios/sucursales/?activo=true').catch(() => ({
        results: [],
      })),
      apiRequest<PaginatedResponse<Caja>>('/caja/cajas/?activo=true').catch(() => ({
        results: [],
      })),
    ]);
    setTenant(tResp.results[0] ?? null);
    setSucursales(sResp.results);
    setCajas(cResp.results);
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar, sucursalId]);

  const guardarNegocio = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tenant) return;
    await apiRequest(`/negocios/tenants/${tenant.id}/`, {
      method: 'PATCH',
      body: JSON.stringify({
        nombre: tenant.nombre,
        razon_social: tenant.razon_social,
        rfc: tenant.rfc,
        telefono: tenant.telefono,
        email: tenant.email,
        configuracion_ticket: tenant.configuracion_ticket,
      }),
    });
    setMensaje('Configuración del negocio y ticket guardada.');
  };

  const crearSucursal = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/negocios/sucursales/', {
      method: 'POST',
      body: JSON.stringify(nuevaSuc),
    });
    setNuevaSuc({ nombre: '', codigo: '', direccion: '', telefono: '' });
    setMensaje('Sucursal creada.');
    cargar();
  };

  const crearCaja = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/caja/cajas/', {
      method: 'POST',
      body: JSON.stringify(nuevaCaja),
    });
    setNuevaCaja({ nombre: '', codigo: '' });
    setMensaje('Caja física registrada en esta sucursal.');
    cargar();
  };

  return (
    <AppShell title="Negocio, Diseño de Ticket y Sucursales">
      {mensaje && (
        <div className="mb-4 flex items-center justify-between rounded-xl bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800 ring-1 ring-indigo-200">
          <span>{mensaje}</span>
          <button onClick={() => setMensaje('')}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Datos fiscales y ticket */}
        {tenant && (
          <form
            onSubmit={guardarNegocio}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-7"
          >
            <h2 className="text-sm font-bold text-slate-900">
              Datos del Negocio y Ticket Térmico (58mm / 80mm)
            </h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  Nombre Comercial
                </label>
                <input
                  type="text"
                  value={tenant.nombre}
                  onChange={(e) => setTenant({ ...tenant, nombre: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">RFC</label>
                <input
                  type="text"
                  value={tenant.rfc}
                  onChange={(e) => setTenant({ ...tenant, rfc: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">Razón Social</label>
                <input
                  type="text"
                  value={tenant.razon_social}
                  onChange={(e) => setTenant({ ...tenant, razon_social: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  Ancho predeterminado del ticket
                </label>
                <select
                  value={tenant.configuracion_ticket.ancho_papel_mm}
                  onChange={(e) =>
                    setTenant({
                      ...tenant,
                      configuracion_ticket: {
                        ...tenant.configuracion_ticket,
                        ancho_papel_mm: Number(e.target.value) as 58 | 80,
                      },
                    })
                  }
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value={80}>80mm (48 columnas)</option>
                  <option value={58}>58mm (32 columnas)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Pie de ticket</label>
                <input
                  type="text"
                  value={tenant.configuracion_ticket.pie_pagina}
                  onChange={(e) =>
                    setTenant({
                      ...tenant,
                      configuracion_ticket: {
                        ...tenant.configuracion_ticket,
                        pie_pagina: e.target.value,
                      },
                    })
                  }
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  Políticas de devolución en ticket
                </label>
                <textarea
                  rows={2}
                  value={tenant.configuracion_ticket.politicas_devolucion}
                  onChange={(e) =>
                    setTenant({
                      ...tenant,
                      configuracion_ticket: {
                        ...tenant.configuracion_ticket,
                        politicas_devolucion: e.target.value,
                      },
                    })
                  }
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            {puede('configuracion.editar') && (
              <button
                type="submit"
                className="flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Save className="h-4 w-4" /> Guardar Configuración
              </button>
            )}
          </form>
        )}

        {/* Sucursales y Cajas */}
        <div className="space-y-6 lg:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Building2 className="h-4 w-4 text-indigo-600" />
              Sucursales ({sucursales.length})
            </h2>
            <div className="mb-4 space-y-2">
              {sucursales.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs"
                >
                  <div>
                    <p className="font-bold text-slate-900">
                      {s.nombre}{' '}
                      <span className="font-mono text-slate-400">({s.codigo})</span>
                    </p>
                    <p className="text-[11px] text-slate-500">{s.direccion || 'Sin dirección'}</p>
                  </div>
                  {s.es_matriz && (
                    <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                      Matriz
                    </span>
                  )}
                </div>
              ))}
            </div>
            {puede('sucursales.crear') && (
              <form onSubmit={crearSucursal} className="space-y-2 border-t border-slate-100 pt-3">
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    required
                    placeholder="Nombre sucursal"
                    value={nuevaSuc.nombre}
                    onChange={(e) => setNuevaSuc({ ...nuevaSuc, nombre: e.target.value })}
                    className="rounded-xl border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                  <input
                    type="text"
                    required
                    placeholder="Código (SUC-02)"
                    value={nuevaSuc.codigo}
                    onChange={(e) => setNuevaSuc({ ...nuevaSuc, codigo: e.target.value })}
                    className="rounded-xl border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                  />
                </div>
                <button
                  type="submit"
                  className="flex items-center gap-1 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  <Plus className="h-3.5 w-3.5" /> Agregar Sucursal
                </button>
              </form>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="mb-3 text-sm font-bold text-slate-900">
              Cajas / Terminales de la Sucursal ({cajas.length})
            </h2>
            <div className="mb-4 space-y-1.5">
              {cajas.map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs"
                >
                  <span className="font-semibold text-slate-800">{c.nombre}</span>
                  <span className="font-mono text-slate-400">{c.codigo}</span>
                </div>
              ))}
            </div>
            {puede('sucursales.editar') && (
              <form onSubmit={crearCaja} className="flex gap-2 border-t border-slate-100 pt-3">
                <input
                  type="text"
                  required
                  placeholder="Nombre (Caja 2)"
                  value={nuevaCaja.nombre}
                  onChange={(e) => setNuevaCaja({ ...nuevaCaja, nombre: e.target.value })}
                  className="flex-1 rounded-xl border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  type="text"
                  required
                  placeholder="CAJA-02"
                  value={nuevaCaja.codigo}
                  onChange={(e) => setNuevaCaja({ ...nuevaCaja, codigo: e.target.value })}
                  className="w-24 rounded-xl border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                />
                <button
                  type="submit"
                  className="rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  + Caja
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
