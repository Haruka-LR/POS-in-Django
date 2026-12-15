'use client';

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Plus, Search, Trash2, X } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { apiRequest, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import type {
  AlertaStock,
  Categoria,
  PaginatedResponse,
  VarianteProducto,
} from '@/lib/types';

export default function CatalogoPage() {
  const { sucursalId, puede } = useAuth();
  const [tab, setTab] = useState<'productos' | 'alertas'>('productos');
  const [variantes, setVariantes] = useState<VarianteProducto[]>([]);
  const [categorias, setCategorias] = useState<Categoria[]>([]);
  const [alertas, setAlertas] = useState<AlertaStock[]>([]);
  const [busqueda, setBusqueda] = useState('');
  const [cargando, setCargando] = useState(true);
  const [mensaje, setMensaje] = useState('');

  // Modal crear producto + variante
  const [modalProducto, setModalProducto] = useState(false);
  const [modalCategoria, setModalCategoria] = useState(false);
  const [catNombre, setCatNombre] = useState('');

  const [formProd, setFormProd] = useState({
    nombre: '',
    categoria: '',
    unidad_medida: 'pieza',
    es_servicio: false,
    nombre_variante: 'Estándar',
    sku: '',
    codigo_barras: '',
    precio_compra: '0.00',
    precio_venta: '0.00',
    tasa_iva: '0.1600',
    tasa_ieps: '0.0000',
    stock_minimo: '5',
  });

  const cargar = useCallback(async () => {
    setCargando(true);
    try {
      const qs = busqueda ? `&search=${encodeURIComponent(busqueda)}` : '';
      const [varsResp, catsResp, alertasResp] = await Promise.all([
        apiRequest<PaginatedResponse<VarianteProducto>>(`/catalogo/variantes/?activo=true${qs}`),
        apiRequest<PaginatedResponse<Categoria>>('/catalogo/categorias/?activo=true'),
        puede('inventario.ver')
          ? apiRequest<{ alertas: AlertaStock[] }>('/catalogo/alertas-stock/').catch(() => ({
              alertas: [],
            }))
          : Promise.resolve({ alertas: [] }),
      ]);
      setVariantes(varsResp.results);
      setCategorias(catsResp.results);
      setAlertas(alertasResp.alertas);
    } finally {
      setCargando(false);
    }
  }, [busqueda, puede]);

  useEffect(() => {
    cargar();
  }, [cargar, sucursalId]);

  const crearCategoria = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/catalogo/categorias/', {
        method: 'POST',
        body: JSON.stringify({ nombre: catNombre.trim() }),
      });
      setCatNombre('');
      setModalCategoria(false);
      setMensaje('Categoría creada.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al crear categoría.');
    }
  };

  const crearProducto = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/catalogo/productos/', {
        method: 'POST',
        body: JSON.stringify({
          nombre: formProd.nombre.trim(),
          categoria: formProd.categoria ? Number(formProd.categoria) : null,
          unidad_medida: formProd.unidad_medida,
          es_servicio: formProd.es_servicio,
          maneja_variantes: formProd.nombre_variante.trim().toLowerCase() !== 'estándar',
          variantes_iniciales: [
            {
              nombre_variante: formProd.nombre_variante.trim() || 'Estándar',
              sku: formProd.sku.trim(),
              codigo_barras: formProd.codigo_barras.trim(),
              precio_compra: formProd.precio_compra,
              precio_venta: formProd.precio_venta,
              tasa_iva: formProd.tasa_iva,
              tasa_ieps: formProd.tasa_ieps,
              stock_minimo: formProd.stock_minimo,
            },
          ],
        }),
      });
      setModalProducto(false);
      setFormProd({
        nombre: '',
        categoria: '',
        unidad_medida: 'pieza',
        es_servicio: false,
        nombre_variante: 'Estándar',
        sku: '',
        codigo_barras: '',
        precio_compra: '0.00',
        precio_venta: '0.00',
        tasa_iva: '0.1600',
        tasa_ieps: '0.0000',
        stock_minimo: '5',
      });
      setMensaje('Producto y variante registrados.');
      cargar();
    } catch (err) {
      setMensaje(err instanceof Error ? err.message : 'Error al crear producto.');
    }
  };

  const desactivarVariante = async (id: number) => {
    if (!confirm('¿Dar de baja lógica esta variante? (No se borra su historial)')) return;
    await apiRequest(`/catalogo/variantes/${id}/`, { method: 'DELETE' });
    setMensaje('Variante desactivada (soft delete).');
    cargar();
  };

  const verCostos = puede('productos.ver_costo');

  return (
    <AppShell title="Catálogo de Productos y Variantes">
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
            onClick={() => setTab('productos')}
            className={`rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'productos'
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200'
            }`}
          >
            Catálogo ({variantes.length})
          </button>
          <button
            onClick={() => setTab('alertas')}
            className={`flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold ${
              tab === 'alertas'
                ? 'bg-rose-600 text-white'
                : 'bg-white text-rose-700 ring-1 ring-rose-200'
            }`}
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            Alertas de Resurtido ({alertas.length})
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              placeholder="Buscar nombre, SKU o barras..."
              className="rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs outline-none focus:border-indigo-500"
            />
          </div>
          {puede('productos.crear') && (
            <>
              <button
                onClick={() => setModalCategoria(true)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                + Categoría
              </button>
              <button
                onClick={() => setModalProducto(true)}
                className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Plus className="h-4 w-4" />
                Nuevo Producto
              </button>
            </>
          )}
        </div>
      </div>

      {tab === 'productos' ? (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">SKU / Barras</th>
                  <th className="px-4 py-3">Producto / Variante</th>
                  {verCostos && <th className="px-4 py-3 text-right">Costo Prom.</th>}
                  <th className="px-4 py-3 text-right">Precio Venta</th>
                  {verCostos && <th className="px-4 py-3 text-right">Margen</th>}
                  <th className="px-4 py-3 text-right">IVA / IEPS</th>
                  <th className="px-4 py-3 text-right">Stock</th>
                  {puede('productos.eliminar') && <th className="w-12 px-3 py-3" />}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {cargando ? (
                  <tr>
                    <td colSpan={8} className="py-10 text-center text-xs text-slate-400">
                      Cargando catálogo...
                    </td>
                  </tr>
                ) : variantes.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="py-10 text-center text-xs text-slate-400">
                      No hay productos registrados todavía.
                    </td>
                  </tr>
                ) : (
                  variantes.map((v) => (
                    <tr key={v.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3 font-mono text-xs">
                        <p className="font-semibold text-slate-800">{v.sku}</p>
                        {v.codigo_barras && (
                          <p className="text-[11px] text-slate-400">{v.codigo_barras}</p>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{v.nombre_completo}</p>
                        <p className="text-xs text-slate-500">{v.unidad_medida}</p>
                      </td>
                      {verCostos && (
                        <td className="px-4 py-3 text-right text-xs text-slate-600">
                          {formatMoney(v.precio_compra)}
                        </td>
                      )}
                      <td className="px-4 py-3 text-right font-bold text-slate-900">
                        {formatMoney(v.precio_efectivo)}
                      </td>
                      {verCostos && (
                        <td className="px-4 py-3 text-right text-xs font-semibold text-emerald-700">
                          {v.margen_porcentaje}%
                        </td>
                      )}
                      <td className="px-4 py-3 text-right text-xs text-slate-500">
                        {(Number(v.tasa_iva) * 100).toFixed(0)}% / {(Number(v.tasa_ieps) * 100).toFixed(0)}%
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            v.es_servicio
                              ? 'bg-sky-50 text-sky-700'
                              : v.bajo_stock
                              ? 'bg-rose-100 text-rose-700'
                              : 'bg-emerald-50 text-emerald-700'
                          }`}
                        >
                          {v.es_servicio ? 'Servicio' : v.stock_sucursal}
                        </span>
                      </td>
                      {puede('productos.eliminar') && (
                        <td className="px-3 py-3 text-right">
                          <button
                            onClick={() => desactivarVariante(v.id)}
                            className="rounded-lg p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            title="Desactivar (Soft Delete)"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-rose-200 bg-white shadow-xs">
          <table className="w-full text-left text-sm">
            <thead className="bg-rose-50 text-xs uppercase text-rose-700">
              <tr>
                <th className="px-4 py-3">SKU</th>
                <th className="px-4 py-3">Producto</th>
                <th className="px-4 py-3 text-right">Stock Actual</th>
                <th className="px-4 py-3 text-right">Stock Mínimo</th>
                <th className="px-4 py-3 text-right">Faltante</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {alertas.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-xs text-slate-400">
                    Todo tu inventario está por encima del stock mínimo.
                  </td>
                </tr>
              ) : (
                alertas.map((a) => (
                  <tr key={a.variante_id}>
                    <td className="px-4 py-3 font-mono text-xs">{a.sku}</td>
                    <td className="px-4 py-3 font-semibold text-slate-900">{a.nombre}</td>
                    <td className="px-4 py-3 text-right font-bold text-rose-600">{a.stock_actual}</td>
                    <td className="px-4 py-3 text-right text-slate-600">{a.stock_minimo}</td>
                    <td className="px-4 py-3 text-right font-semibold text-amber-700">
                      {a.faltante}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Modal Categoría */}
      {modalCategoria && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={crearCategoria} className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Nueva Categoría</h3>
            <input
              type="text"
              required
              autoFocus
              value={catNombre}
              onChange={(e) => setCatNombre(e.target.value)}
              placeholder="Ej. Papelería, Bebidas, Ropa"
              className="mt-3 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModalCategoria(false)}
                className="rounded-xl px-4 py-2 text-xs text-slate-600 hover:bg-slate-100"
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

      {/* Modal Producto + Variante */}
      {modalProducto && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form
            onSubmit={crearProducto}
            className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"
          >
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Nuevo Producto / Variante</h3>
              <button type="button" onClick={() => setModalProducto(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-700">Nombre *</label>
                <input
                  type="text"
                  required
                  value={formProd.nombre}
                  onChange={(e) => setFormProd({ ...formProd, nombre: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Categoría</label>
                <select
                  value={formProd.categoria}
                  onChange={(e) => setFormProd({ ...formProd, categoria: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Sin categoría</option>
                  {categorias.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nombre}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Variante / Presentación
                </label>
                <input
                  type="text"
                  value={formProd.nombre_variante}
                  onChange={(e) => setFormProd({ ...formProd, nombre_variante: e.target.value })}
                  placeholder="Estándar, Talla M, 500ml..."
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">SKU *</label>
                <input
                  type="text"
                  required
                  value={formProd.sku}
                  onChange={(e) => setFormProd({ ...formProd, sku: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Código de Barras
                </label>
                <input
                  type="text"
                  value={formProd.codigo_barras}
                  onChange={(e) => setFormProd({ ...formProd, codigo_barras: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Precio Compra (Costo)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={formProd.precio_compra}
                  onChange={(e) => setFormProd({ ...formProd, precio_compra: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Precio Venta *
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  required
                  value={formProd.precio_venta}
                  onChange={(e) => setFormProd({ ...formProd, precio_venta: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">IVA</label>
                <select
                  value={formProd.tasa_iva}
                  onChange={(e) => setFormProd({ ...formProd, tasa_iva: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="0.1600">16% (General)</option>
                  <option value="0.0800">8% (Frontera)</option>
                  <option value="0.0000">0% / Exento</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Stock Mínimo (alerta)
                </label>
                <input
                  type="number"
                  step="0.001"
                  min="0"
                  value={formProd.stock_minimo}
                  onChange={(e) => setFormProd({ ...formProd, stock_minimo: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Unidad</label>
                <select
                  value={formProd.unidad_medida}
                  onChange={(e) => setFormProd({ ...formProd, unidad_medida: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="pieza">Pieza</option>
                  <option value="kg">Kilogramo</option>
                  <option value="litro">Litro</option>
                  <option value="caja">Caja</option>
                  <option value="paquete">Paquete</option>
                  <option value="servicio">Servicio</option>
                </select>
              </div>
              <label className="flex items-center gap-2 pt-6 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={formProd.es_servicio}
                  onChange={(e) => setFormProd({ ...formProd, es_servicio: e.target.checked })}
                />
                Es servicio (sin control de stock)
              </label>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModalProducto(false)}
                className="rounded-xl px-4 py-2 text-xs text-slate-600 hover:bg-slate-100"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Guardar Producto
              </button>
            </div>
          </form>
        </div>
      )}
    </AppShell>
  );
}
