'use client';

import { useCallback, useEffect, useState } from 'react';
import { ArrowDownCircle, ArrowUpCircle, Lock, Unlock, X } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest, formatDateTime, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type { MovimientoEfectivo, PaginatedResponse, TurnoCaja } from '@/lib/types';

export default function CajaPage() {
  const { sucursalId, puede } = useAuth();
  const [turnoActual, setTurnoActual] = useState<TurnoCaja | null>(null);
  const [turnos, setTurnos] = useState<TurnoCaja[]>([]);
  const [movimientos, setMovimientos] = useState<MovimientoEfectivo[]>([]);
  const [mensaje, setMensaje] = useState('');

  const [fondoInicial, setFondoInicial] = useState('500.00');
  const [movForm, setMovForm] = useState({ tipo: 'salida', monto: '', motivo: '' });
  const [modalCerrar, setModalCerrar] = useState(false);
  const [cierreForm, setCierreForm] = useState({
    efectivo_contado: '',
    tarjeta_contada: '',
    transferencia_contada: '',
    notas_cierre: '',
  });

  const cargar = useCallback(async () => {
    const [actualResp, turnosResp, movsResp] = await Promise.all([
      apiRequest<{ turno_abierto: TurnoCaja | null }>('/caja/turnos/actual/').catch(() => ({
        turno_abierto: null,
      })),
      apiRequest<PaginatedResponse<TurnoCaja>>('/caja/turnos/').catch(() => ({ results: [] })),
      apiRequest<PaginatedResponse<MovimientoEfectivo>>('/caja/movimientos/').catch(() => ({
        results: [],
      })),
    ]);
    setTurnoActual(actualResp.turno_abierto);
    setTurnos(turnosResp.results);
    setMovimientos(movsResp.results);
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar, sucursalId]);

  const abrirTurno = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/caja/turnos/abrir/', {
        method: 'POST',
        body: JSON.stringify({ fondo_inicial: fondoInicial }),
      });
      setMensaje('Turno abierto correctamente.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'No se pudo abrir turno.');
    }
  };

  const registrarMovimiento = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/caja/movimientos/', {
        method: 'POST',
        body: JSON.stringify(movForm),
      });
      setMovForm({ tipo: 'salida', monto: '', motivo: '' });
      setMensaje('Movimiento de efectivo registrado.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al registrar movimiento.');
    }
  };

  const cerrarTurno = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!turnoActual) return;
    try {
      await apiRequest(`/caja/turnos/${turnoActual.id}/cerrar/`, {
        method: 'POST',
        body: JSON.stringify({
          efectivo_contado: cierreForm.efectivo_contado,
          ...(cierreForm.tarjeta_contada ? { tarjeta_contada: cierreForm.tarjeta_contada } : {}),
          ...(cierreForm.transferencia_contada
            ? { transferencia_contada: cierreForm.transferencia_contada }
            : {}),
          notas_cierre: cierreForm.notas_cierre,
        }),
      });
      setModalCerrar(false);
      setCierreForm({
        efectivo_contado: '',
        tarjeta_contada: '',
        transferencia_contada: '',
        notas_cierre: '',
      });
      setMensaje('Corte de caja cerrado correctamente.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al cerrar turno.');
    }
  };

  const verArqueos = puede('caja.ver_arqueos');

  return (
    <AppShell title="Cortes de Caja y Turnos">
      {mensaje && (
        <div className="mb-4 flex items-center justify-between rounded-xl bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800 ring-1 ring-indigo-200">
          <span>{mensaje}</span>
          <button onClick={() => setMensaje('')}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Turno activo + entradas/salidas */}
      <div className="mb-6 grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="mb-3 text-sm font-bold text-slate-900">Estado de tu Turno</h2>
          {turnoActual ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between rounded-xl bg-emerald-50 p-4 ring-1 ring-emerald-200">
                <div>
                  <p className="text-sm font-bold text-emerald-900">
                    Turno #{turnoActual.id} — {turnoActual.caja_nombre}
                  </p>
                  <p className="text-xs text-emerald-700">
                    Abierto: {formatDateTime(turnoActual.fecha_apertura)} · Fondo:{' '}
                    <strong>{formatMoney(turnoActual.fondo_inicial)}</strong>
                  </p>
                </div>
                <Unlock className="h-6 w-6 text-emerald-600" />
              </div>
              {puede('caja.hacer_corte') && (
                <button
                  onClick={() => setModalCerrar(true)}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-slate-900 py-2.5 text-xs font-bold text-white hover:bg-slate-800"
                >
                  <Lock className="h-4 w-4" />
                  Hacer Corte / Cierre Ciego
                </button>
              )}
            </div>
          ) : (
            <form onSubmit={abrirTurno} className="space-y-3">
              <p className="text-xs text-slate-500">
                No tienes un turno abierto en esta sucursal. Indica tu fondo inicial para comenzar.
              </p>
              <div className="flex gap-2">
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  required
                  value={fondoInicial}
                  onChange={(e) => setFondoInicial(e.target.value)}
                  className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm font-bold"
                  placeholder="Fondo inicial"
                />
                <button
                  type="submit"
                  className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Abrir Turno
                </button>
              </div>
            </form>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="mb-3 text-sm font-bold text-slate-900">
            Entradas / Salidas de Efectivo en Caja
          </h2>
          <form onSubmit={registrarMovimiento} className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <select
                value={movForm.tipo}
                onChange={(e) => setMovForm({ ...movForm, tipo: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold"
              >
                <option value="salida">Salida (retiro / pago proveedor)</option>
                <option value="entrada">Entrada (cambio / ingreso)</option>
              </select>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                placeholder="Monto"
                value={movForm.monto}
                onChange={(e) => setMovForm({ ...movForm, monto: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-bold"
              />
            </div>
            <input
              type="text"
              required
              placeholder="Motivo obligatorio (ej. Pago a proveedor de agua)"
              value={movForm.motivo}
              onChange={(e) => setMovForm({ ...movForm, motivo: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
            />
            <button
              type="submit"
              disabled={!turnoActual}
              className="rounded-xl bg-amber-500 px-4 py-2 text-xs font-bold text-white hover:bg-amber-600 disabled:opacity-40"
            >
              Registrar Movimiento
            </button>
          </form>
        </div>
      </div>

      {/* Historial de turnos / arqueos */}
      <div className="mb-6 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div className="border-b border-slate-100 px-5 py-3.5">
          <h2 className="text-sm font-bold text-slate-900">
            Historial de Turnos {verArqueos ? '(Arqueo Completo)' : '(Vista Cajero — Cierre Ciego)'}
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Turno / Caja</th>
                <th className="px-4 py-3">Cajero</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3 text-right">Fondo</th>
                <th className="px-4 py-3 text-right">Contado</th>
                {verArqueos && <th className="px-4 py-3 text-right">Esperado</th>}
                {verArqueos && <th className="px-4 py-3 text-right">Diferencia</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {turnos.map((t) => {
                const diff = Number(t.diferencia_efectivo ?? 0);
                return (
                  <tr key={t.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <p className="font-bold text-slate-900">
                        #{t.id} · {t.caja_nombre}
                      </p>
                      <p className="text-[11px] text-slate-400">{formatDateTime(t.fecha_apertura)}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{t.usuario_username}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-0.5 font-semibold ${
                          t.estado === 'abierto'
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {t.estado}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">{formatMoney(t.fondo_inicial)}</td>
                    <td className="px-4 py-3 text-right font-semibold">
                      {t.efectivo_contado !== null ? formatMoney(t.efectivo_contado) : '—'}
                    </td>
                    {verArqueos && (
                      <td className="px-4 py-3 text-right">
                        {t.estado === 'cerrado' ? formatMoney(t.efectivo_esperado) : '—'}
                      </td>
                    )}
                    {verArqueos && (
                      <td
                        className={`px-4 py-3 text-right font-bold ${
                          t.estado !== 'cerrado'
                            ? 'text-slate-400'
                            : diff < 0
                            ? 'text-rose-600'
                            : diff > 0
                            ? 'text-amber-600'
                            : 'text-emerald-600'
                        }`}
                      >
                        {t.estado === 'cerrado' ? formatMoney(diff) : '—'}
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Últimos movimientos de efectivo */}
      {movimientos.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="mb-3 text-xs font-bold uppercase text-slate-500">
            Últimos Movimientos de Efectivo
          </h3>
          <div className="space-y-2">
            {movimientos.slice(0, 10).map((m) => (
              <div
                key={m.id}
                className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-2 text-xs"
              >
                <div className="flex items-center gap-2">
                  {m.tipo === 'entrada' ? (
                    <ArrowDownCircle className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <ArrowUpCircle className="h-4 w-4 text-rose-600" />
                  )}
                  <span className="font-medium text-slate-800">{m.motivo}</span>
                  <span className="text-slate-400">· {m.usuario_username}</span>
                </div>
                <span
                  className={`font-bold ${
                    m.tipo === 'entrada' ? 'text-emerald-700' : 'text-rose-700'
                  }`}
                >
                  {m.tipo === 'entrada' ? '+' : '-'}
                  {formatMoney(m.monto)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Modal Cierre Ciego */}
      {modalCerrar && turnoActual && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={cerrarTurno} className="w-full max-w-md space-y-3 rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">
              Cierre Ciego — Turno #{turnoActual.id}
            </h3>
            <p className="text-xs text-slate-500">
              Cuenta físicamente el dinero en cajón e ingrésalo. El sistema calculará las diferencias automáticamente.
            </p>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Efectivo físico contado *
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                autoFocus
                value={cierreForm.efectivo_contado}
                onChange={(e) => setCierreForm({ ...cierreForm, efectivo_contado: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-base font-bold"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs text-slate-600">Vouchers Tarjeta (opc.)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={cierreForm.tarjeta_contada}
                  onChange={(e) => setCierreForm({ ...cierreForm, tarjeta_contada: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Transferencias (opc.)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={cierreForm.transferencia_contada}
                  onChange={(e) =>
                    setCierreForm({ ...cierreForm, transferencia_contada: e.target.value })
                  }
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <textarea
              rows={2}
              placeholder="Notas de cierre (opcional)"
              value={cierreForm.notas_cierre}
              onChange={(e) => setCierreForm({ ...cierreForm, notas_cierre: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalCerrar(false)} className="px-4 py-2 text-xs">
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-slate-900 px-5 py-2 text-xs font-bold text-white"
              >
                Confirmar Corte
              </button>
            </div>
          </form>
        </div>
      )}
    </AppShell>
  );
}
