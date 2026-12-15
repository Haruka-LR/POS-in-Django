'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Clock,
  DollarSign,
  Receipt,
  TrendingUp,
  Users,
} from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type { DashboardData } from '@/lib/types';

export default function DashboardPage() {
  const { sucursalId, puede } = useAuth();
  const [desde, setDesde] = useState('');
  const [hasta, setHasta] = useState('');
  const [todasSucursales, setTodasSucursales] = useState(false);
  const [data, setData] = useState<DashboardData | null>(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  const cargar = useCallback(async () => {
    setCargando(true);
    setError('');
    try {
      const qs = new URLSearchParams({
        ...(desde ? { desde } : {}),
        ...(hasta ? { hasta } : {}),
        ...(todasSucursales ? { todas_sucursales: 'true' } : {}),
      });
      const query = qs.toString();
      const resp = await apiRequest<DashboardData>(
        `/reportes/dashboard/${query ? `?${query}` : ''}`
      );
      setData(resp);
      if (!desde) setDesde(resp.periodo.desde);
      if (!hasta) setHasta(resp.periodo.hasta);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo cargar el dashboard.');
    } finally {
      setCargando(false);
    }
  }, [desde, hasta, todasSucursales]);

  useEffect(() => {
    cargar();
  }, [cargar, sucursalId]);

  const maxHora = Math.max(
    1,
    ...(data?.horas_pico.por_hora.map((h) => Number(h.total)) ?? [1])
  );

  return (
    <AppShell title="Dashboard Operativo">
      {/* Filtros */}
      <div className="mb-5 flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Desde</label>
          <input
            type="date"
            value={desde}
            onChange={(e) => setDesde(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Hasta</label>
          <input
            type="date"
            value={hasta}
            onChange={(e) => setHasta(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <label className="flex items-center gap-2 pb-1.5 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={todasSucursales}
            onChange={(e) => setTodasSucursales(e.target.checked)}
            className="rounded border-slate-300"
          />
          Consolidar todas las sucursales
        </label>
        <button
          onClick={cargar}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
        >
          Actualizar
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700 ring-1 ring-rose-200">
          {error}
        </div>
      )}

      {cargando || !data ? (
        <p className="py-12 text-center text-sm text-slate-500">Cargando indicadores...</p>
      ) : (
        <div className="space-y-6">
          {/* Tarjetas KPI */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-semibold uppercase">Ventas Netas</span>
                <DollarSign className="h-4 w-4 text-emerald-600" />
              </div>
              <p className="mt-2 text-2xl font-extrabold text-slate-900">
                {formatMoney(data.resumen.ventas_netas)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Brutas: {formatMoney(data.resumen.ventas_brutas)} · Dev:{' '}
                {formatMoney(data.resumen.devoluciones_total)}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-semibold uppercase">Ticket Promedio</span>
                <Receipt className="h-4 w-4 text-indigo-600" />
              </div>
              <p className="mt-2 text-2xl font-extrabold text-slate-900">
                {formatMoney(data.resumen.ticket_promedio)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {data.resumen.numero_tickets} tickets cobrados
              </p>
            </div>

            {puede('reportes.ver_utilidad') && data.resumen.utilidad_bruta_estimada !== undefined ? (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5 shadow-xs">
                <div className="flex items-center justify-between text-emerald-700">
                  <span className="text-xs font-semibold uppercase">Utilidad Bruta</span>
                  <TrendingUp className="h-4 w-4" />
                </div>
                <p className="mt-2 text-2xl font-extrabold text-emerald-900">
                  {formatMoney(data.resumen.utilidad_bruta_estimada)}
                </p>
                <p className="mt-1 text-xs text-emerald-700">
                  Margen: {data.resumen.margen_bruto_porcentaje}% · Costo:{' '}
                  {formatMoney(data.resumen.costo_vendido)}
                </p>
              </div>
            ) : (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex items-center justify-between text-slate-500">
                  <span className="text-xs font-semibold uppercase">Hora Pico</span>
                  <Clock className="h-4 w-4 text-amber-600" />
                </div>
                <p className="mt-2 text-2xl font-extrabold text-slate-900">
                  {data.horas_pico.hora_pico ? data.horas_pico.hora_pico.etiqueta : 'Sin ventas'}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {data.horas_pico.hora_pico
                    ? `${data.horas_pico.hora_pico.tickets} tickets (${formatMoney(data.horas_pico.hora_pico.total)})`
                    : 'Aún no hay actividad'}
                </p>
              </div>
            )}

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-semibold uppercase">Alertas Operativas</span>
                <AlertTriangle className="h-4 w-4 text-amber-500" />
              </div>
              <div className="mt-2 space-y-1 text-xs text-slate-700">
                <p>
                  Bajo stock: <strong className="text-rose-600">{data.alertas.productos_bajo_stock}</strong>
                </p>
                <p>
                  En espera: <strong className="text-amber-600">{data.alertas.tickets_en_espera}</strong>
                </p>
                <p className="flex items-center gap-1">
                  <Users className="h-3.5 w-3.5 text-slate-400" />
                  Por cobrar: <strong>{formatMoney(data.alertas.cuentas_por_cobrar_total)}</strong>
                </p>
              </div>
            </div>
          </div>

          {/* Horas pico + Métodos de pago */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Ventas por Hora (Horas Pico)</h2>
                {data.horas_pico.hora_pico && (
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                    Pico: {data.horas_pico.hora_pico.etiqueta} (
                    {formatMoney(data.horas_pico.hora_pico.total)})
                  </span>
                )}
              </div>
              {data.horas_pico.por_hora.length === 0 ? (
                <p className="py-10 text-center text-xs text-slate-400">
                  Sin ventas registradas en este periodo.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {data.horas_pico.por_hora.map((h) => {
                    const pct = Math.max(4, Math.round((Number(h.total) / maxHora) * 100));
                    return (
                      <div key={h.hora} className="flex items-center gap-3 text-xs">
                        <span className="w-12 font-mono font-semibold text-slate-600">
                          {h.etiqueta}
                        </span>
                        <div className="flex-1 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-5 rounded-full bg-indigo-600 transition-all"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <span className="w-28 text-right font-semibold text-slate-800">
                          {formatMoney(h.total)} ({h.tickets})
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
              <h2 className="mb-4 text-sm font-bold text-slate-900">Ingresos por Método de Pago</h2>
              {data.por_metodo_pago.length === 0 ? (
                <p className="py-10 text-center text-xs text-slate-400">Sin pagos en el periodo.</p>
              ) : (
                <div className="space-y-3">
                  {data.por_metodo_pago.map((m) => (
                    <div
                      key={m.metodo}
                      className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-3"
                    >
                      <div>
                        <p className="text-sm font-semibold capitalize text-slate-900">{m.metodo}</p>
                        <p className="text-xs text-slate-500">{m.operaciones} operaciones</p>
                      </div>
                      <span className="text-sm font-bold text-slate-900">
                        {formatMoney(m.total)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Top productos */}
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-sm font-bold text-slate-900">Productos Más Vendidos</h2>
            </div>
            {data.top_productos.length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                Todavía no hay ventas en este periodo.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-5 py-3">SKU</th>
                      <th className="px-5 py-3">Producto</th>
                      <th className="px-5 py-3 text-right">Unidades</th>
                      <th className="px-5 py-3 text-right">Ingresos</th>
                      {puede('reportes.ver_utilidad') && (
                        <th className="px-5 py-3 text-right">Utilidad Est.</th>
                      )}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.top_productos.map((p) => (
                      <tr key={p.variante_id} className="hover:bg-slate-50">
                        <td className="px-5 py-3 font-mono text-xs text-slate-500">{p.sku}</td>
                        <td className="px-5 py-3 font-medium text-slate-900">{p.nombre}</td>
                        <td className="px-5 py-3 text-right">{p.unidades_vendidas}</td>
                        <td className="px-5 py-3 text-right font-semibold">
                          {formatMoney(p.ingresos_totales)}
                        </td>
                        {puede('reportes.ver_utilidad') && (
                          <td className="px-5 py-3 text-right font-semibold text-emerald-700">
                            {formatMoney(p.utilidad_estimada)}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
