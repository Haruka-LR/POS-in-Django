'use client';

import { useCallback, useEffect, useState } from 'react';
import { Printer, RotateCcw, X, XCircle } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { SupervisorPinModal, type CredencialesSupervisor } from '@/components/SupervisorPinModal';
import { TicketModal } from '@/components/TicketModal';
import { apiRequest, formatDateTime, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type { PaginatedResponse, Venta } from '@/lib/types';

export default function VentasPage() {
  const { sucursalId, puede } = useAuth();
  const [ventas, setVentas] = useState<Venta[]>([]);
  const [estadoFiltro, setEstadoFiltro] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [ticketId, setTicketId] = useState<number | null>(null);

  // Cancelación con PIN supervisor
  const [ventaCancelar, setVentaCancelar] = useState<{ venta: Venta; motivo: string } | null>(null);

  // Devolución parcial/total
  const [ventaDevolver, setVentaDevolver] = useState<Venta | null>(null);
  const [devForm, setDevForm] = useState({
    detalleVentaId: 0,
    cantidad: '1',
    estadoProducto: 'buen_estado',
    resolucion: 'reembolso_efectivo',
    motivo: '',
  });
  const [pedirPinDevolucion, setPedirPinDevolucion] = useState(false);

  const cargar = useCallback(async () => {
    const qs = estadoFiltro ? `?estado=${estadoFiltro}` : '';
    const resp = await apiRequest<PaginatedResponse<Venta>>(`/ventas/${qs}`);
    setVentas(resp.results);
  }, [estadoFiltro]);

  useEffect(() => {
    cargar();
  }, [cargar, sucursalId]);

  const iniciarCancelacion = (venta: Venta) => {
    const motivo = prompt(`Motivo obligatorio para cancelar ${venta.folio}:`);
    if (!motivo || motivo.trim().length < 3) return;
    setVentaCancelar({ venta, motivo: motivo.trim() });
  };

  const ejecutarCancelacion = async (creds: CredencialesSupervisor) => {
    if (!ventaCancelar) return;
    await apiRequest(`/ventas/${ventaCancelar.venta.id}/cancelar/`, {
      method: 'POST',
      body: JSON.stringify({
        motivo: ventaCancelar.motivo,
        reingresar_inventario: true,
        ...creds,
      }),
    });
    setVentaCancelar(null);
    setMensaje(`Venta ${ventaCancelar.venta.folio} cancelada y stock reingresado.`);
    cargar();
  };

  const abrirModalDevolucion = (v: Venta) => {
    setVentaDevolver(v);
    setDevForm({
      detalleVentaId: v.detalles[0]?.id ?? 0,
      cantidad: '1',
      estadoProducto: 'buen_estado',
      resolucion: v.cliente ? 'nota_credito' : 'reembolso_efectivo',
      motivo: '',
    });
  };

  const ejecutarDevolucion = async (creds: CredencialesSupervisor) => {
    if (!ventaDevolver) return;
    await apiRequest('/ventas/devoluciones/', {
      method: 'POST',
      body: JSON.stringify({
        venta: ventaDevolver.id,
        motivo: devForm.motivo.trim(),
        resolucion: devForm.resolucion,
        detalles: [
          {
            detalle_venta: devForm.detalleVentaId,
            cantidad: devForm.cantidad,
            estado_producto: devForm.estadoProducto,
          },
        ],
        ...creds,
      }),
    });
    setPedirPinDevolucion(false);
    setVentaDevolver(null);
    setMensaje('Devolución procesada y auditada correctamente.');
    cargar();
  };

  return (
    <AppShell title="Historial de Ventas, Tickets y Devoluciones">
      {mensaje && (
        <div className="mb-4 flex items-center justify-between rounded-xl bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800 ring-1 ring-indigo-200">
          <span>{mensaje}</span>
          <button onClick={() => setMensaje('')}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        {[
          { val: '', label: 'Todas' },
          { val: 'completada', label: 'Completadas' },
          { val: 'en_espera', label: 'En Espera' },
          { val: 'devuelta_parcial', label: 'Dev. Parcial' },
          { val: 'devuelta', label: 'Devueltas' },
          { val: 'cancelada', label: 'Canceladas' },
        ].map((f) => (
          <button
            key={f.val}
            onClick={() => setEstadoFiltro(f.val)}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold ${
              estadoFiltro === f.val
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Folio / Fecha</th>
                <th className="px-4 py-3">Cliente / Cajero</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3">Pagos</th>
                <th className="px-4 py-3 text-right">Total</th>
                <th className="px-4 py-3 text-right">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ventas.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-slate-400">
                    No hay ventas con este filtro.
                  </td>
                </tr>
              ) : (
                ventas.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <p className="font-mono font-bold text-slate-900">
                        {v.folio}
                        {v.creada_offline && (
                          <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-800">
                            OFFLINE
                          </span>
                        )}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {formatDateTime(v.fecha_venta_cliente)}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-800">
                        {v.cliente_nombre || 'Público en General'}
                      </p>
                      <p className="text-[11px] text-slate-400">Cajero: {v.cajero_username}</p>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-semibold ${
                          v.estado === 'completada'
                            ? 'bg-emerald-50 text-emerald-700'
                            : v.estado === 'cancelada'
                            ? 'bg-rose-50 text-rose-700'
                            : 'bg-amber-50 text-amber-700'
                        }`}
                      >
                        {v.estado}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {v.pagos.map((p) => `${p.metodo} (${formatMoney(p.monto)})`).join(', ') || '—'}
                    </td>
                    <td className="px-4 py-3 text-right text-sm font-bold text-slate-900">
                      {formatMoney(v.total)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-1.5">
                        <button
                          onClick={() => setTicketId(v.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-200"
                        >
                          <Printer className="h-3.5 w-3.5" /> Ticket
                        </button>
                        {(v.estado === 'completada' || v.estado === 'devuelta_parcial') &&
                          puede('ventas.devolver') && (
                            <button
                              onClick={() => abrirModalDevolucion(v)}
                              className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 font-semibold text-amber-800 hover:bg-amber-100"
                            >
                              <RotateCcw className="h-3.5 w-3.5" /> Devolver
                            </button>
                          )}
                        {v.estado === 'completada' && puede('ventas.cancelar') && (
                          <button
                            onClick={() => iniciarCancelacion(v)}
                            className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2.5 py-1 font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            <XCircle className="h-3.5 w-3.5" /> Cancelar
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Datos Devolución */}
      {ventaDevolver && !pedirPinDevolucion && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPedirPinDevolucion(true);
            }}
            className="w-full max-w-md space-y-3 rounded-2xl bg-white p-6 shadow-2xl"
          >
            <h3 className="text-base font-bold text-slate-900">
              Devolución — {ventaDevolver.folio}
            </h3>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Artículo</label>
              <select
                value={devForm.detalleVentaId}
                onChange={(e) => setDevForm({ ...devForm, detalleVentaId: Number(e.target.value) })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
              >
                {ventaDevolver.detalles.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.nombre_producto_snapshot} (Cant: {d.cantidad} · {formatMoney(d.precio_unitario)})
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Cantidad</label>
                <input
                  type="number"
                  step="0.001"
                  min="0.001"
                  required
                  value={devForm.cantidad}
                  onChange={(e) => setDevForm({ ...devForm, cantidad: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Estado físico</label>
                <select
                  value={devForm.estadoProducto}
                  onChange={(e) => setDevForm({ ...devForm, estadoProducto: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                >
                  <option value="buen_estado">Buen estado (reingresa a stock)</option>
                  <option value="danado">Dañado / Merma (no reingresa)</option>
                </select>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Resolución</label>
              <select
                value={devForm.resolucion}
                onChange={(e) => setDevForm({ ...devForm, resolucion: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
              >
                <option value="reembolso_efectivo">Reembolso en efectivo</option>
                <option value="nota_credito">Nota de crédito (saldo a favor cliente)</option>
                <option value="ajuste_credito">Ajuste a saldo fiado</option>
              </select>
            </div>
            <textarea
              required
              minLength={3}
              rows={2}
              placeholder="Motivo obligatorio de la devolución..."
              value={devForm.motivo}
              onChange={(e) => setDevForm({ ...devForm, motivo: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setVentaDevolver(null)} className="px-4 py-2 text-xs">
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-amber-600 px-5 py-2 text-xs font-bold text-white"
              >
                Solicitar PIN Supervisor
              </button>
            </div>
          </form>
        </div>
      )}

      {pedirPinDevolucion && ventaDevolver && (
        <SupervisorPinModal
          titulo="Autorizar Devolución"
          descripcion={`Requiere PIN de Encargado/Admin para devolver ${ventaDevolver.folio}`}
          onConfirm={ejecutarDevolucion}
          onClose={() => setPedirPinDevolucion(false)}
        />
      )}

      {ventaCancelar && (
        <SupervisorPinModal
          titulo="Autorizar Cancelación"
          descripcion={`Requiere PIN de supervisor para cancelar ${ventaCancelar.venta.folio}`}
          onConfirm={ejecutarCancelacion}
          onClose={() => setVentaCancelar(null)}
        />
      )}

      {ticketId && <TicketModal ventaId={ticketId} onClose={() => setTicketId(null)} />}
    </AppShell>
  );
}
