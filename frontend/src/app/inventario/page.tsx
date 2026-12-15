'use client';

import { useCallback, useEffect, useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, CheckCircle2, Plus, X, XCircle } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest, formatDateTime, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type {
  Compra,
  MovimientoKardex,
  PaginatedResponse,
  Proveedor,
  VarianteProducto,
} from '@/lib/types';

export default function InventarioPage() {
  const { sucursalId, puede } = useAuth();
  const [tab, setTab] = useState<'kardex' | 'ajustes' | 'compras'>('kardex');
  const [kardex, setKardex] = useState<MovimientoKardex[]>([]);
  const [compras, setCompras] = useState<Compra[]>([]);
  const [proveedores, setProveedores] = useState<Proveedor[]>([]);
  const [variantes, setVariantes] = useState<VarianteProducto[]>([]);
  const [mensaje, setMensaje] = useState('');

  // Form ajuste/merma
  const [ajuste, setAjuste] = useState({
    variante: '',
    tipo: 'ajuste_entrada',
    cantidad: '1',
    motivo: '',
  });

  // Form proveedor
  const [modalProv, setModalProv] = useState(false);
  const [provForm, setProvForm] = useState({ nombre: '', rfc: '', telefono: '', contacto: '' });

  // Form compra rápida
  const [modalCompra, setModalCompra] = useState(false);
  const [compraForm, setCompraForm] = useState({
    proveedor: '',
    numero_factura: '',
    variante: '',
    cantidad: '10',
    costo_unitario: '50.00',
    confirmar_inmediatamente: true,
  });

  const cargar = useCallback(async () => {
    const [kResp, cResp, pResp, vResp] = await Promise.all([
      puede('inventario.ver_kardex')
        ? apiRequest<PaginatedResponse<MovimientoKardex>>('/inventario/kardex/').catch(() => ({
            results: [],
          }))
        : Promise.resolve({ results: [] }),
      puede('compras.ver')
        ? apiRequest<PaginatedResponse<Compra>>('/inventario/compras/').catch(() => ({
            results: [],
          }))
        : Promise.resolve({ results: [] }),
      puede('proveedores.ver')
        ? apiRequest<PaginatedResponse<Proveedor>>('/inventario/proveedores/?activo=true').catch(
            () => ({ results: [] })
          )
        : Promise.resolve({ results: [] }),
      apiRequest<PaginatedResponse<VarianteProducto>>('/catalogo/variantes/?activo=true').catch(
        () => ({ results: [] })
      ),
    ]);
    setKardex(kResp.results);
    setCompras(cResp.results);
    setProveedores(pResp.results);
    setVariantes(vResp.results);
  }, [puede]);

  useEffect(() => {
    cargar();
  }, [cargar, sucursalId]);

  const registrarAjuste = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/inventario/ajustes/', {
        method: 'POST',
        body: JSON.stringify({
          variante: Number(ajuste.variante),
          tipo: ajuste.tipo,
          cantidad: ajuste.cantidad,
          motivo: ajuste.motivo.trim(),
        }),
      });
      setAjuste({ variante: '', tipo: 'ajuste_entrada', cantidad: '1', motivo: '' });
      setMensaje('Movimiento registrado en Kardex auditado.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al registrar ajuste.');
    }
  };

  const crearProveedor = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/inventario/proveedores/', {
      method: 'POST',
      body: JSON.stringify(provForm),
    });
    setModalProv(false);
    setProvForm({ nombre: '', rfc: '', telefono: '', contacto: '' });
    setMensaje('Proveedor registrado.');
    cargar();
  };

  const crearCompra = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/inventario/compras/', {
        method: 'POST',
        body: JSON.stringify({
          proveedor: Number(compraForm.proveedor),
          numero_factura: compraForm.numero_factura,
          confirmar_inmediatamente: compraForm.confirmar_inmediatamente,
          detalles: [
            {
              variante: Number(compraForm.variante),
              cantidad: compraForm.cantidad,
              costo_unitario: compraForm.costo_unitario,
            },
          ],
        }),
      });
      setModalCompra(false);
      setMensaje('Compra registrada (stock y costo promedio actualizados si se confirmó).');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al registrar compra.');
    }
  };

  const confirmarCompra = async (id: number) => {
    await apiRequest(`/inventario/compras/${id}/confirmar/`, { method: 'POST' });
    setMensaje('Compra confirmada: inventario y costo promedio actualizados.');
    cargar();
  };

  const cancelarCompra = async (id: number) => {
    const motivo = prompt('Motivo obligatorio de cancelación de compra:');
    if (!motivo || motivo.trim().length < 3) return;
    await apiRequest(`/inventario/compras/${id}/cancelar/`, {
      method: 'POST',
      body: JSON.stringify({ motivo }),
    });
    setMensaje('Compra cancelada y stock revertido en Kardex.');
    cargar();
  };

  return (
    <AppShell title="Inventario, Kardex y Compras">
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
            onClick={() => setTab('kardex')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'kardex'
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            Kardex Auditado ({kardex.length})
          </button>
          <button
            onClick={() => setTab('ajustes')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'ajustes'
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            Mermas y Ajustes
          </button>
          <button
            onClick={() => setTab('compras')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'compras'
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            Proveedores y Compras ({compras.length})
          </button>
        </div>

        {tab === 'compras' && (
          <div className="flex gap-2">
            {puede('proveedores.crear') && (
              <button
                onClick={() => setModalProv(true)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700"
              >
                + Proveedor
              </button>
            )}
            {puede('compras.crear') && (
              <button
                onClick={() => setModalCompra(true)}
                className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
              >
                <Plus className="h-4 w-4" />
                Registrar Compra
              </button>
            )}
          </div>
        )}
      </div>

      {tab === 'kardex' && (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Fecha</th>
                  <th className="px-4 py-3">Producto</th>
                  <th className="px-4 py-3">Tipo</th>
                  <th className="px-4 py-3 text-right">Cantidad</th>
                  <th className="px-4 py-3 text-right">Stock Ant → Nuevo</th>
                  <th className="px-4 py-3">Motivo</th>
                  <th className="px-4 py-3">Usuario</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {kardex.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-slate-400">
                      Sin movimientos de Kardex todavía.
                    </td>
                  </tr>
                ) : (
                  kardex.map((m) => (
                    <tr key={m.id} className="hover:bg-slate-50">
                      <td className="px-4 py-2.5 text-slate-500">{formatDateTime(m.creado_en)}</td>
                      <td className="px-4 py-2.5 font-semibold text-slate-900">
                        {m.variante_nombre}{' '}
                        <span className="font-mono text-[10px] text-slate-400">({m.variante_sku})</span>
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ${
                            m.es_entrada
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-rose-50 text-rose-700'
                          }`}
                        >
                          {m.es_entrada ? (
                            <ArrowDownLeft className="h-3 w-3" />
                          ) : (
                            <ArrowUpRight className="h-3 w-3" />
                          )}
                          {m.tipo}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-right font-bold">
                        {m.es_entrada ? '+' : '-'}
                        {m.cantidad}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-slate-600">
                        {m.stock_anterior} → <strong>{m.stock_nuevo}</strong>
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">{m.motivo || '—'}</td>
                      <td className="px-4 py-2.5 text-slate-500">{m.usuario_username}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'ajustes' && (
        <form
          onSubmit={registrarAjuste}
          className="max-w-lg space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <h2 className="text-sm font-bold text-slate-900">
            Registrar Ajuste Manual, Merma o Caducidad
          </h2>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Producto *</label>
            <select
              required
              value={ajuste.variante}
              onChange={(e) => setAjuste({ ...ajuste, variante: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Selecciona variante...</option>
              {variantes
                .filter((v) => !v.es_servicio)
                .map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.nombre_completo} [{v.sku}] (Stock: {v.stock_sucursal})
                  </option>
                ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Tipo *</label>
              <select
                value={ajuste.tipo}
                onChange={(e) => setAjuste({ ...ajuste, tipo: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="ajuste_entrada">Ajuste (Entrada +)</option>
                <option value="ajuste_salida">Ajuste (Salida -)</option>
                <option value="merma">Merma / Daño (-)</option>
                <option value="caducidad">Caducidad (-)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Cantidad *</label>
              <input
                type="number"
                step="0.001"
                min="0.001"
                required
                value={ajuste.cantidad}
                onChange={(e) => setAjuste({ ...ajuste, cantidad: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Motivo obligatorio (auditoría) *
            </label>
            <textarea
              required
              minLength={3}
              rows={2}
              value={ajuste.motivo}
              onChange={(e) => setAjuste({ ...ajuste, motivo: e.target.value })}
              placeholder="Ej. Conteo físico mensual / empaque roto..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Aplicar Movimiento en Kardex
          </button>
        </form>
      )}

      {tab === 'compras' && (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Folio</th>
                    <th className="px-4 py-3">Proveedor</th>
                    <th className="px-4 py-3">Factura</th>
                    <th className="px-4 py-3">Estado</th>
                    <th className="px-4 py-3 text-right">Total</th>
                    <th className="px-4 py-3 text-right">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {compras.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-10 text-center text-xs text-slate-400">
                        Sin compras registradas.
                      </td>
                    </tr>
                  ) : (
                    compras.map((c) => (
                      <tr key={c.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-mono text-xs font-bold">{c.folio}</td>
                        <td className="px-4 py-3 font-medium text-slate-900">
                          {c.proveedor_nombre}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {c.numero_factura || '—'}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                              c.estado === 'confirmada'
                                ? 'bg-emerald-50 text-emerald-700'
                                : c.estado === 'cancelada'
                                ? 'bg-rose-50 text-rose-700'
                                : 'bg-amber-50 text-amber-700'
                            }`}
                          >
                            {c.estado}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right font-bold">{formatMoney(c.total)}</td>
                        <td className="px-4 py-3 text-right">
                          <div className="flex justify-end gap-1.5">
                            {c.estado === 'borrador' && puede('compras.confirmar') && (
                              <button
                                onClick={() => confirmarCompra(c.id)}
                                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white"
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" /> Confirmar
                              </button>
                            )}
                            {c.estado !== 'cancelada' && puede('compras.cancelar') && (
                              <button
                                onClick={() => cancelarCompra(c.id)}
                                className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-600"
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
        </div>
      )}

      {/* Modal Proveedor */}
      {modalProv && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={crearProveedor} className="w-full max-w-sm space-y-3 rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Nuevo Proveedor</h3>
            <input
              type="text"
              required
              placeholder="Nombre comercial *"
              value={provForm.nombre}
              onChange={(e) => setProvForm({ ...provForm, nombre: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="RFC"
              value={provForm.rfc}
              onChange={(e) => setProvForm({ ...provForm, rfc: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Contacto"
              value={provForm.contacto}
              onChange={(e) => setProvForm({ ...provForm, contacto: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Teléfono"
              value={provForm.telefono}
              onChange={(e) => setProvForm({ ...provForm, telefono: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalProv(false)}
                className="rounded-xl px-4 py-2 text-xs text-slate-600"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
              >
                Guardar
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Compra */}
      {modalCompra && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={crearCompra} className="w-full max-w-md space-y-3 rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Registrar Compra / Nota de Entrada</h3>
            <select
              required
              value={compraForm.proveedor}
              onChange={(e) => setCompraForm({ ...compraForm, proveedor: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Selecciona proveedor *</option>
              {proveedores.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nombre}
                </option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Número de factura / remisión"
              value={compraForm.numero_factura}
              onChange={(e) => setCompraForm({ ...compraForm, numero_factura: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              required
              value={compraForm.variante}
              onChange={(e) => setCompraForm({ ...compraForm, variante: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Producto a ingresar *</option>
              {variantes
                .filter((v) => !v.es_servicio)
                .map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.nombre_completo} [{v.sku}]
                  </option>
                ))}
            </select>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="number"
                step="0.001"
                min="0.001"
                required
                placeholder="Cantidad"
                value={compraForm.cantidad}
                onChange={(e) => setCompraForm({ ...compraForm, cantidad: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="number"
                step="0.01"
                min="0"
                required
                placeholder="Costo unitario"
                value={compraForm.costo_unitario}
                onChange={(e) => setCompraForm({ ...compraForm, costo_unitario: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={compraForm.confirmar_inmediatamente}
                onChange={(e) =>
                  setCompraForm({ ...compraForm, confirmar_inmediatamente: e.target.checked })
                }
              />
              Confirmar inmediatamente (suma stock y recalcula costo promedio)
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalCompra(false)}
                className="rounded-xl px-4 py-2 text-xs text-slate-600"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white"
              >
                Registrar Compra
              </button>
            </div>
          </form>
        </div>
      )}
    </AppShell>
  );
}
