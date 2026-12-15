'use client';

import { useCallback, useEffect, useState } from 'react';
import { Banknote, History, Plus, Search, X } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest, formatDateTime, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type { AbonoCliente, Cliente, PaginatedResponse } from '@/lib/types';

export default function ClientesPage() {
  const { puede } = useAuth();
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [busqueda, setBusqueda] = useState('');
  const [mensaje, setMensaje] = useState('');

  const [modalNuevo, setModalNuevo] = useState(false);
  const [form, setForm] = useState({
    nombre: '',
    telefono: '',
    email: '',
    rfc: '',
    permite_credito: false,
    limite_credito: '0.00',
  });

  const [clienteAbono, setClienteAbono] = useState<Cliente | null>(null);
  const [abonoForm, setAbonoForm] = useState({
    monto: '',
    metodo: 'efectivo',
    referencia: '',
    notas: '',
  });

  const [historial, setHistorial] = useState<{
    cliente: Cliente;
    ventas: { id: number; folio: string; estado: string; total: string; saldo_credito: string; fecha_venta_cliente: string }[];
    abonos: AbonoCliente[];
  } | null>(null);

  const cargar = useCallback(async () => {
    const qs = busqueda ? `&search=${encodeURIComponent(busqueda)}` : '';
    const resp = await apiRequest<PaginatedResponse<Cliente>>(`/clientes/?activo=true${qs}`);
    setClientes(resp.results);
  }, [busqueda]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const crearCliente = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload: Record<string, unknown> = {
        nombre: form.nombre.trim(),
        telefono: form.telefono.trim(),
        email: form.email.trim(),
        rfc: form.rfc.trim(),
      };
      if (puede('clientes.gestionar_credito')) {
        payload.permite_credito = form.permite_credito;
        payload.limite_credito = form.limite_credito;
      }
      await apiRequest('/clientes/', { method: 'POST', body: JSON.stringify(payload) });
      setModalNuevo(false);
      setForm({ nombre: '', telefono: '', email: '', rfc: '', permite_credito: false, limite_credito: '0.00' });
      setMensaje('Cliente registrado.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al registrar cliente.');
    }
  };

  const registrarAbono = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!clienteAbono) return;
    try {
      await apiRequest('/clientes/abonos/', {
        method: 'POST',
        body: JSON.stringify({
          cliente: clienteAbono.id,
          metodo: abonoForm.metodo,
          monto: abonoForm.monto,
          referencia: abonoForm.referencia,
          notas: abonoForm.notas,
        }),
      });
      setClienteAbono(null);
      setAbonoForm({ monto: '', metodo: 'efectivo', referencia: '', notas: '' });
      setMensaje('Abono aplicado correctamente.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al registrar abono.');
    }
  };

  const verHistorial = async (id: number) => {
    const data = await apiRequest<{
      cliente: Cliente;
      ventas: { id: number; folio: string; estado: string; total: string; saldo_credito: string; fecha_venta_cliente: string }[];
      abonos: AbonoCliente[];
    }>(`/clientes/${id}/historial/`);
    setHistorial(data);
  };

  return (
    <AppShell title="Clientes y Cuentas por Cobrar">
      {mensaje && (
        <div className="mb-4 flex items-center justify-between rounded-xl bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800 ring-1 ring-indigo-200">
          <span>{mensaje}</span>
          <button onClick={() => setMensaje('')}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
            placeholder="Buscar cliente, teléfono o RFC..."
            className="rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs outline-none focus:border-indigo-500"
          />
        </div>
        {puede('clientes.crear') && (
          <button
            onClick={() => setModalNuevo(true)}
            className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Nuevo Cliente
          </button>
        )}
      </div>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Cliente</th>
                <th className="px-4 py-3">Contacto</th>
                <th className="px-4 py-3 text-right">Límite Crédito</th>
                <th className="px-4 py-3 text-right">Saldo Pendiente</th>
                <th className="px-4 py-3 text-right">Saldo a Favor</th>
                <th className="px-4 py-3 text-right">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {clientes.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-xs text-slate-400">
                    Sin clientes registrados.
                  </td>
                </tr>
              ) : (
                clientes.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{c.nombre}</p>
                      {c.rfc && <p className="font-mono text-[11px] text-slate-400">{c.rfc}</p>}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <p>{c.telefono || '—'}</p>
                      <p className="text-slate-400">{c.email}</p>
                    </td>
                    <td className="px-4 py-3 text-right text-xs">
                      {c.permite_credito ? formatMoney(c.limite_credito) : 'Sin crédito'}
                    </td>
                    <td className="px-4 py-3 text-right font-bold text-rose-600">
                      {formatMoney(c.saldo_pendiente)}
                    </td>
                    <td className="px-4 py-3 text-right font-semibold text-emerald-700">
                      {formatMoney(c.saldo_a_favor)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-1.5">
                        {Number(c.saldo_pendiente) > 0 && puede('clientes.registrar_abono') && (
                          <button
                            onClick={() => {
                              setClienteAbono(c);
                              setAbonoForm({
                                monto: c.saldo_pendiente,
                                metodo: 'efectivo',
                                referencia: '',
                                notas: '',
                              });
                            }}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white"
                          >
                            <Banknote className="h-3.5 w-3.5" /> Abonar
                          </button>
                        )}
                        <button
                          onClick={() => verHistorial(c.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-200"
                        >
                          <History className="h-3.5 w-3.5" /> Historial
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Nuevo Cliente */}
      {modalNuevo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={crearCliente} className="w-full max-w-md space-y-3 rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Nuevo Cliente</h3>
            <input
              type="text"
              required
              placeholder="Nombre completo *"
              value={form.nombre}
              onChange={(e) => setForm({ ...form, nombre: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                type="text"
                placeholder="Teléfono"
                value={form.telefono}
                onChange={(e) => setForm({ ...form, telefono: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="RFC"
                value={form.rfc}
                onChange={(e) => setForm({ ...form, rfc: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <input
              type="email"
              placeholder="Correo electrónico"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            {puede('clientes.gestionar_credito') && (
              <div className="rounded-xl bg-slate-50 p-3 space-y-2">
                <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
                  <input
                    type="checkbox"
                    checked={form.permite_credito}
                    onChange={(e) => setForm({ ...form, permite_credito: e.target.checked })}
                  />
                  Habilitar crédito / fiado
                </label>
                {form.permite_credito && (
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    placeholder="Límite de crédito"
                    value={form.limite_credito}
                    onChange={(e) => setForm({ ...form, limite_credito: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                )}
              </div>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalNuevo(false)} className="px-4 py-2 text-xs">
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white"
              >
                Guardar
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Abono */}
      {clienteAbono && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={registrarAbono} className="w-full max-w-sm space-y-3 rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Abono — {clienteAbono.nombre}</h3>
            <p className="text-xs text-slate-500">
              Saldo actual: <strong className="text-rose-600">{formatMoney(clienteAbono.saldo_pendiente)}</strong>
            </p>
            <input
              type="number"
              step="0.01"
              min="0.01"
              max={clienteAbono.saldo_pendiente}
              required
              value={abonoForm.monto}
              onChange={(e) => setAbonoForm({ ...abonoForm, monto: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-bold"
            />
            <select
              value={abonoForm.metodo}
              onChange={(e) => setAbonoForm({ ...abonoForm, metodo: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="efectivo">Efectivo (entra a turno de caja)</option>
              <option value="tarjeta">Tarjeta</option>
              <option value="transferencia">Transferencia</option>
            </select>
            <input
              type="text"
              placeholder="Referencia / notas"
              value={abonoForm.notas}
              onChange={(e) => setAbonoForm({ ...abonoForm, notas: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setClienteAbono(null)} className="px-4 py-2 text-xs">
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-emerald-600 px-5 py-2 text-xs font-semibold text-white"
              >
                Registrar Abono
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Historial */}
      {historial && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Historial — {historial.cliente.nombre}
                </h3>
                <p className="text-xs text-slate-500">
                  Pendiente: {formatMoney(historial.cliente.saldo_pendiente)} · A favor:{' '}
                  {formatMoney(historial.cliente.saldo_a_favor)}
                </p>
              </div>
              <button onClick={() => setHistorial(null)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>

            <h4 className="mb-2 text-xs font-bold uppercase text-slate-500">Compras</h4>
            <div className="mb-5 space-y-1.5">
              {historial.ventas.length === 0 ? (
                <p className="text-xs text-slate-400">Sin compras registradas.</p>
              ) : (
                historial.ventas.map((v) => (
                  <div
                    key={v.id}
                    className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs"
                  >
                    <span>
                      <strong>{v.folio}</strong> · {formatDateTime(v.fecha_venta_cliente)} ({v.estado})
                    </span>
                    <span className="font-bold">
                      {formatMoney(v.total)}
                      {Number(v.saldo_credito) > 0 && (
                        <span className="ml-2 text-rose-600">
                          (Fiado {formatMoney(v.saldo_credito)})
                        </span>
                      )}
                    </span>
                  </div>
                ))
              )}
            </div>

            <h4 className="mb-2 text-xs font-bold uppercase text-slate-500">Abonos</h4>
            <div className="space-y-1.5">
              {historial.abonos.length === 0 ? (
                <p className="text-xs text-slate-400">Sin abonos registrados.</p>
              ) : (
                historial.abonos.map((a) => (
                  <div
                    key={a.id}
                    className="flex items-center justify-between rounded-xl bg-emerald-50/70 px-3 py-2 text-xs"
                  >
                    <span>
                      <strong>{a.folio}</strong> · {formatDateTime(a.creado_en)} ({a.metodo})
                    </span>
                    <span className="font-bold text-emerald-700">
                      +{formatMoney(a.monto)} (Restó a {formatMoney(a.saldo_nuevo)})
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
