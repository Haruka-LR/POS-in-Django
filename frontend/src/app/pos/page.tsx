'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRightLeft,
  Barcode,
  Banknote,
  CheckCircle2,
  Clock,
  CreditCard,
  Minus,
  PauseCircle,
  Plus,
  Printer,
  RefreshCw,
  Search,
  Trash2,
  UserCheck,
  Wallet,
  WifiOff,
  X,
} from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { TicketModal } from '@/components/TicketModal';
import { abrirTicketPdf, apiRequest, formatMoney } from '@/lib/api';
import { useAuth } from '@/lib/auth-context';
import {
  buscarEnCatalogoLocal,
  encolarVentaOffline,
  obtenerCatalogoLocal,
  sincronizarCatalogoOffline,
} from '@/lib/offline-db';
import type {
  CatalogoSyncItem,
  Cliente,
  PaginatedResponse,
  TurnoCaja,
  Venta,
} from '@/lib/types';

interface ItemCarrito {
  varianteId: number;
  sku: string;
  nombre: string;
  unidad: string;
  precioUnitario: number;
  cantidad: number;
  descuento: number;
  stockDisponible: number;
  esServicio: boolean;
}

interface PagoDraft {
  id: string;
  metodo: 'efectivo' | 'tarjeta' | 'transferencia' | 'credito';
  monto: string;
  montoRecibido: string;
  referencia: string;
}

export default function PosPage() {
  const { sucursalId, online, refrescarConteoOffline } = useAuth();

  const scannerRef = useRef<HTMLInputElement>(null);

  const [turno, setTurno] = useState<TurnoCaja | null>(null);
  const [cargandoTurno, setCargandoTurno] = useState(true);
  const [fondoInicial, setFondoInicial] = useState('500.00');
  const [abriendoTurno, setAbriendoTurno] = useState(false);

  const [query, setQuery] = useState('');
  const [resultados, setResultados] = useState<CatalogoSyncItem[]>([]);
  const [catalogoCount, setCatalogoCount] = useState(0);
  const [sincronizandoCat, setSincronizandoCat] = useState(false);

  const [carrito, setCarrito] = useState<ItemCarrito[]>([]);
  const [ventaEnEsperaId, setVentaEnEsperaId] = useState<number | null>(null);
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [clienteId, setClienteId] = useState<number | null>(null);
  const [notas, setNotas] = useState('');

  // Modales
  const [modalCobro, setModalCobro] = useState(false);
  const [pagos, setPagos] = useState<PagoDraft[]>([]);
  const [procesandoCobro, setProcesandoCobro] = useState(false);
  const [errorCobro, setErrorCobro] = useState('');

  const [modalEspera, setModalEspera] = useState(false);
  const [ticketsEnEspera, setTicketsEnEspera] = useState<Venta[]>([]);
  const [modalAparcar, setModalAparcar] = useState(false);
  const [etiquetaEspera, setEtiquetaEspera] = useState('');

  const [ventaCompletada, setVentaCompletada] = useState<{
    id: number | null;
    folio: string;
    total: string;
    cambio: string;
    offline: boolean;
  } | null>(null);
  const [ticketModalId, setTicketModalId] = useState<number | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const mostrarToast = useCallback((msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  }, []);

  const enfocarEscaner = useCallback(() => {
    setTimeout(() => scannerRef.current?.focus(), 30);
  }, []);

  const totalCarrito = useMemo(
    () =>
      carrito.reduce((acc, it) => {
        const sub = it.cantidad * it.precioUnitario - it.descuento;
        return acc + Math.max(0, sub);
      }, 0),
    [carrito]
  );

  const clienteSeleccionado = useMemo(
    () => clientes.find((c) => c.id === clienteId) ?? null,
    [clientes, clienteId]
  );

  const cargarEstadoInicial = useCallback(async () => {
    setCargandoTurno(true);
    try {
      const local = await obtenerCatalogoLocal();
      setCatalogoCount(local.length);

      if (navigator.onLine) {
        const [turnoResp, clientesResp] = await Promise.all([
          apiRequest<{ turno_abierto: TurnoCaja | null }>('/caja/turnos/actual/').catch(() => ({
            turno_abierto: null,
          })),
          apiRequest<PaginatedResponse<Cliente>>('/clientes/?activo=true').catch(() => ({
            count: 0,
            next: null,
            previous: null,
            results: [],
          })),
        ]);
        setTurno(turnoResp.turno_abierto);
        setClientes(clientesResp.results);

        sincronizarCatalogoOffline(sucursalId)
          .then(async () => {
            const updated = await obtenerCatalogoLocal();
            setCatalogoCount(updated.length);
          })
          .catch(() => undefined);
      }
    } finally {
      setCargandoTurno(false);
      enfocarEscaner();
    }
  }, [enfocarEscaner, sucursalId]);

  useEffect(() => {
    cargarEstadoInicial();
  }, [cargarEstadoInicial]);

  const agregarAlCarrito = useCallback(
    (item: CatalogoSyncItem) => {
      setCarrito((prev) => {
        const idx = prev.findIndex((p) => p.varianteId === item.id);
        if (idx >= 0) {
          const copia = [...prev];
          copia[idx] = { ...copia[idx], cantidad: copia[idx].cantidad + 1 };
          return copia;
        }
        return [
          ...prev,
          {
            varianteId: item.id,
            sku: item.sku,
            nombre: item.nombre_completo,
            unidad: item.unidad_medida,
            precioUnitario: Number(item.precio_venta),
            cantidad: 1,
            descuento: 0,
            stockDisponible: Number(item.stock_actual),
            esServicio: item.es_servicio,
          },
        ];
      });
      setQuery('');
      setResultados([]);
      enfocarEscaner();
    },
    [enfocarEscaner]
  );

  // Búsqueda instantánea (local IndexedDB primero, fallback online)
  useEffect(() => {
    const q = query.trim();
    if (!q) {
      setResultados([]);
      return;
    }
    let cancelado = false;
    (async () => {
      const local = await buscarEnCatalogoLocal(q);
      if (!cancelado && local.resultados.length > 0) {
        setResultados(local.resultados);
        return;
      }
      if (online) {
        try {
          const remote = await apiRequest<{
            match_exacto: boolean;
            resultados: CatalogoSyncItem[];
          }>(`/catalogo/buscar/?q=${encodeURIComponent(q)}`);
          if (!cancelado) setResultados(remote.resultados);
        } catch {
          if (!cancelado) setResultados([]);
        }
      }
    })();
    return () => {
      cancelado = true;
    };
  }, [query, online]);

  const handleScanEnter = async (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const q = query.trim();
    if (!q) return;

    const local = await buscarEnCatalogoLocal(q);
    if (local.matchExacto && local.resultados[0]) {
      agregarAlCarrito(local.resultados[0]);
      return;
    }
    if (online) {
      try {
        const remote = await apiRequest<{
          match_exacto: boolean;
          resultados: CatalogoSyncItem[];
        }>(`/catalogo/buscar/?q=${encodeURIComponent(q)}`);
        if (remote.match_exacto && remote.resultados[0]) {
          agregarAlCarrito(remote.resultados[0]);
          return;
        }
        if (remote.resultados.length === 1) {
          agregarAlCarrito(remote.resultados[0]);
          return;
        }
        setResultados(remote.resultados);
        return;
      } catch {
        // continúa con resultados locales
      }
    }
    if (local.resultados.length === 1) {
      agregarAlCarrito(local.resultados[0]);
    }
  };

  const limpiarCarrito = useCallback(() => {
    setCarrito([]);
    setVentaEnEsperaId(null);
    setClienteId(null);
    setNotas('');
    setQuery('');
    setResultados([]);
    enfocarEscaner();
  }, [enfocarEscaner]);

  const abrirModalCobro = useCallback(() => {
    if (carrito.length === 0) return;
    setErrorCobro('');
    const totalStr = totalCarrito.toFixed(2);
    setPagos([
      {
        id: crypto.randomUUID(),
        metodo: 'efectivo',
        monto: totalStr,
        montoRecibido: totalStr,
        referencia: '',
      },
    ]);
    setModalCobro(true);
  }, [carrito.length, totalCarrito]);

  const cargarTicketsEnEspera = useCallback(async () => {
    try {
      const data = await apiRequest<Venta[]>('/ventas/en-espera/');
      setTicketsEnEspera(data);
      setModalEspera(true);
    } catch (err) {
      mostrarToast(err instanceof Error ? err.message : 'No se pudieron cargar tickets en espera.');
    }
  }, [mostrarToast]);

  // Atajos de teclado globales del POS (F2, F4, F6, F8, ESC)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'F2') {
        e.preventDefault();
        abrirModalCobro();
      } else if (e.key === 'F4') {
        e.preventDefault();
        if (carrito.length > 0 && !modalCobro) {
          limpiarCarrito();
          mostrarToast('Carrito limpiado (F4)');
        }
      } else if (e.key === 'F6') {
        e.preventDefault();
        if (carrito.length > 0 && !modalCobro && online) {
          setModalAparcar(true);
        }
      } else if (e.key === 'F8') {
        e.preventDefault();
        if (online) cargarTicketsEnEspera();
      } else if (e.key === 'Escape') {
        if (ticketModalId) {
          setTicketModalId(null);
        } else if (modalCobro) {
          setModalCobro(false);
        } else if (modalAparcar) {
          setModalAparcar(false);
        } else if (modalEspera) {
          setModalEspera(false);
        } else if (ventaCompletada) {
          setVentaCompletada(null);
        } else {
          setQuery('');
          setResultados([]);
        }
        enfocarEscaner();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    abrirModalCobro,
    cargarTicketsEnEspera,
    carrito.length,
    enfocarEscaner,
    limpiarCarrito,
    modalAparcar,
    modalCobro,
    modalEspera,
    mostrarToast,
    online,
    ticketModalId,
    ventaCompletada,
  ]);

  const handleAbrirTurno = async (e: React.FormEvent) => {
    e.preventDefault();
    setAbriendoTurno(true);
    try {
      const nuevoTurno = await apiRequest<TurnoCaja>('/caja/turnos/abrir/', {
        method: 'POST',
        body: JSON.stringify({ fondo_inicial: fondoInicial }),
      });
      setTurno(nuevoTurno);
      mostrarToast(`Turno #${nuevoTurno.id} abierto con ${formatMoney(nuevoTurno.fondo_inicial)}`);
      enfocarEscaner();
    } catch (err) {
      mostrarToast(err instanceof Error ? err.message : 'No se pudo abrir el turno.');
    } finally {
      setAbriendoTurno(false);
    }
  };

  const handleSyncCatalogo = async () => {
    setSincronizandoCat(true);
    try {
      await sincronizarCatalogoOffline(sucursalId, true);
      const local = await obtenerCatalogoLocal();
      setCatalogoCount(local.length);
      mostrarToast(`Catálogo sincronizado (${local.length} productos en IndexedDB)`);
    } catch {
      mostrarToast('No se pudo sincronizar el catálogo.');
    } finally {
      setSincronizandoCat(false);
      enfocarEscaner();
    }
  };

  const handleAparcarTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload = {
        cliente: clienteId,
        en_espera: true,
        etiqueta_espera: etiquetaEspera.trim() || 'Ticket en espera',
        notas,
        detalles: carrito.map((it) => ({
          variante: it.varianteId,
          cantidad: it.cantidad.toFixed(3),
          descuento: it.descuento.toFixed(2),
        })),
      };
      const v = ventaEnEsperaId
        ? await apiRequest<Venta>(`/ventas/${ventaEnEsperaId}/`, {
            method: 'PATCH',
            body: JSON.stringify(payload),
          })
        : await apiRequest<Venta>('/ventas/', {
            method: 'POST',
            body: JSON.stringify(payload),
          });
      setModalAparcar(false);
      setEtiquetaEspera('');
      limpiarCarrito();
      mostrarToast(`Ticket ${v.folio} aparcado en espera`);
    } catch (err) {
      mostrarToast(err instanceof Error ? err.message : 'Error al aparcar el ticket.');
    }
  };

  const reanudarTicket = (v: Venta) => {
    setVentaEnEsperaId(v.id);
    setClienteId(v.cliente);
    setNotas(v.notas);
    setCarrito(
      v.detalles.map((d) => ({
        varianteId: d.variante,
        sku: d.sku_snapshot,
        nombre: d.nombre_producto_snapshot,
        unidad: d.unidad_medida_snapshot,
        precioUnitario: Number(d.precio_unitario),
        cantidad: Number(d.cantidad),
        descuento: Number(d.descuento),
        stockDisponible: 999,
        esServicio: false,
      }))
    );
    setModalEspera(false);
    mostrarToast(`Reanudado ${v.folio}`);
    enfocarEscaner();
  };

  const descartarTicket = async (ventaId: number) => {
    await apiRequest(`/ventas/${ventaId}/descartar/`, {
      method: 'POST',
      body: JSON.stringify({ motivo: 'Descartado desde pantalla de caja' }),
    });
    setTicketsEnEspera((prev) => prev.filter((t) => t.id !== ventaId));
    mostrarToast('Ticket descartado (estado cancelado)');
  };

  // Totales del modal de pagos mixtos
  const sumaPagos = useMemo(
    () => pagos.reduce((acc, p) => acc + (Number(p.monto) || 0), 0),
    [pagos]
  );
  const faltantePago = useMemo(() => Number((totalCarrito - sumaPagos).toFixed(2)), [totalCarrito, sumaPagos]);
  const cambioCalculado = useMemo(
    () =>
      pagos.reduce((acc, p) => {
        if (p.metodo !== 'efectivo') return acc;
        const m = Number(p.monto) || 0;
        const rec = Number(p.montoRecibido) || 0;
        return acc + Math.max(0, rec - m);
      }, 0),
    [pagos]
  );

  const agregarMetodoPago = () => {
    const restante = Math.max(0, faltantePago).toFixed(2);
    setPagos((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        metodo: 'tarjeta',
        monto: restante,
        montoRecibido: restante,
        referencia: '',
      },
    ]);
  };

  const confirmarCobro = async () => {
    setErrorCobro('');
    if (Math.abs(faltantePago) > 0.009) {
      setErrorCobro(
        `La suma de los pagos (${formatMoney(sumaPagos)}) debe coincidir con el total (${formatMoney(totalCarrito)}).`
      );
      return;
    }

    const tieneCredito = pagos.some((p) => p.metodo === 'credito');
    if (tieneCredito && !clienteId) {
      setErrorCobro('Selecciona un cliente con crédito habilitado para cobrar a crédito/fiado.');
      return;
    }

    const pagosPayload = pagos.map((p) => ({
      metodo: p.metodo,
      monto: Number(p.monto).toFixed(2),
      ...(p.metodo === 'efectivo'
        ? { monto_recibido: Number(p.montoRecibido || p.monto).toFixed(2) }
        : {}),
      referencia: p.referencia,
    }));

    const clientUuid = crypto.randomUUID();
    setProcesandoCobro(true);

    const guardarComoOffline = async () => {
      await encolarVentaOffline({
        client_uuid: clientUuid,
        sucursal_id: sucursalId,
        cliente: clienteId,
        notas,
        fecha_venta_cliente: new Date().toISOString(),
        total_estimado: totalCarrito,
        detalles: carrito.map((it) => ({
          variante: it.varianteId,
          nombre: it.nombre,
          sku: it.sku,
          cantidad: it.cantidad.toFixed(3),
          precio_unitario: it.precioUnitario.toFixed(2),
          descuento: it.descuento.toFixed(2),
        })),
        pagos: pagosPayload,
        estado_sync: 'pendiente',
      });
      await refrescarConteoOffline();
      setModalCobro(false);
      setVentaCompletada({
        id: null,
        folio: `OFFLINE-${clientUuid.slice(0, 6).toUpperCase()}`,
        total: totalCarrito.toFixed(2),
        cambio: cambioCalculado.toFixed(2),
        offline: true,
      });
      limpiarCarrito();
    };

    try {
      if (!online) {
        await guardarComoOffline();
        return;
      }

      let venta: Venta;
      if (ventaEnEsperaId) {
        venta = await apiRequest<Venta>(`/ventas/${ventaEnEsperaId}/cobrar/`, {
          method: 'POST',
          body: JSON.stringify({ cliente: clienteId, pagos: pagosPayload }),
        });
      } else {
        venta = await apiRequest<Venta>('/ventas/', {
          method: 'POST',
          body: JSON.stringify({
            client_uuid: clientUuid,
            cliente: clienteId,
            notas,
            detalles: carrito.map((it) => ({
              variante: it.varianteId,
              cantidad: it.cantidad.toFixed(3),
              descuento: it.descuento.toFixed(2),
            })),
            pagos: pagosPayload,
          }),
        });
      }

      setModalCobro(false);
      setVentaCompletada({
        id: venta.id,
        folio: venta.folio,
        total: venta.total,
        cambio: venta.cambio_entregado,
        offline: false,
      });
      limpiarCarrito();
      sincronizarCatalogoOffline(sucursalId).catch(() => undefined);
    } catch (err) {
      // Si falló por pérdida de conexión real (TypeError en fetch), guardamos offline automáticamente
      if (err instanceof TypeError) {
        await guardarComoOffline();
        return;
      }
      setErrorCobro(err instanceof Error ? err.message : 'Error al procesar el cobro.');
    } finally {
      setProcesandoCobro(false);
    }
  };

  return (
    <AppShell title="Caja POS — Cobro Rápido">
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      {/* Barra de turno + atajos */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
        <div className="flex flex-wrap items-center gap-3">
          {cargandoTurno ? (
            <span className="text-xs text-slate-500">Verificando turno...</span>
          ) : turno ? (
            <div className="flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200">
              <Wallet className="h-3.5 w-3.5" />
              <span>
                Turno #{turno.id} ({turno.caja_nombre}) · Fondo {formatMoney(turno.fondo_inicial)}
              </span>
            </div>
          ) : online ? (
            <form onSubmit={handleAbrirTurno} className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-amber-700">Sin turno abierto:</span>
              <input
                type="number"
                step="0.01"
                min="0"
                value={fondoInicial}
                onChange={(e) => setFondoInicial(e.target.value)}
                className="w-28 rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
                placeholder="Fondo inicial"
              />
              <button
                type="submit"
                disabled={abriendoTurno}
                className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                {abriendoTurno ? 'Abriendo...' : 'Abrir Turno'}
              </button>
            </form>
          ) : (
            <span className="flex items-center gap-1.5 text-xs font-semibold text-amber-700">
              <WifiOff className="h-4 w-4" /> Modo Offline activo (ventas se encolarán en IndexedDB)
            </span>
          )}

          <button
            onClick={handleSyncCatalogo}
            disabled={!online || sincronizandoCat}
            className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${sincronizandoCat ? 'animate-spin' : ''}`} />
            Caché local: {catalogoCount} SKUs
          </button>
        </div>

        <div className="hidden flex-wrap items-center gap-2 text-[11px] text-slate-500 md:flex">
          <span className="rounded bg-slate-100 px-1.5 py-0.5">
            <kbd className="font-bold text-slate-700">F2</kbd> Cobrar
          </span>
          <span className="rounded bg-slate-100 px-1.5 py-0.5">
            <kbd className="font-bold text-slate-700">F4</kbd> Limpiar
          </span>
          <span className="rounded bg-slate-100 px-1.5 py-0.5">
            <kbd className="font-bold text-slate-700">F6</kbd> Aparcar
          </span>
          <span className="rounded bg-slate-100 px-1.5 py-0.5">
            <kbd className="font-bold text-slate-700">F8</kbd> En espera
          </span>
          <span className="rounded bg-slate-100 px-1.5 py-0.5">
            <kbd className="font-bold text-slate-700">ESC</kbd> Cancelar
          </span>
        </div>
      </div>

      {/* Layout Principal POS (2 columnas) */}
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Columna izquierda: Escáner + Carrito */}
        <div className="flex flex-col gap-4 lg:col-span-8">
          {/* Barra de escaneo / búsqueda con autofocus constante */}
          <div className="relative rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="relative flex items-center">
              <Barcode className="pointer-events-none absolute left-3.5 h-5 w-5 text-indigo-600" />
              <input
                ref={scannerRef}
                type="text"
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleScanEnter}
                placeholder="Escanea código de barras o escribe nombre / SKU y presiona Enter..."
                className="w-full rounded-xl border-2 border-indigo-200 bg-indigo-50/30 py-3 pl-11 pr-10 text-base font-medium text-slate-900 outline-none transition focus:border-indigo-600 focus:bg-white"
              />
              {query ? (
                <button
                  onClick={() => {
                    setQuery('');
                    setResultados([]);
                    enfocarEscaner();
                  }}
                  className="absolute right-3 rounded-lg p-1 text-slate-400 hover:bg-slate-100"
                >
                  <X className="h-4 w-4" />
                </button>
              ) : (
                <Search className="pointer-events-none absolute right-3.5 h-4 w-4 text-slate-400" />
              )}
            </div>

            {resultados.length > 0 && (
              <div className="mt-2 max-h-64 divide-y divide-slate-100 overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-lg">
                {resultados.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => agregarAlCarrito(item)}
                    className="flex w-full items-center justify-between px-4 py-2.5 text-left transition hover:bg-indigo-50"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900">
                        {item.nombre_completo}
                      </p>
                      <p className="text-xs text-slate-500">
                        SKU: {item.sku} {item.codigo_barras ? `· Barras: ${item.codigo_barras}` : ''} ·
                        Stock: {item.es_servicio ? 'Servicio' : item.stock_actual}
                      </p>
                    </div>
                    <span className="ml-4 shrink-0 text-sm font-bold text-indigo-700">
                      {formatMoney(item.precio_venta)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Tabla de carrito */}
          <div className="flex-1 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-bold text-slate-800">
                  Ticket actual ({carrito.reduce((a, b) => a + b.cantidad, 0)} art.)
                </h2>
                {ventaEnEsperaId && (
                  <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                    Reanudado #{ventaEnEsperaId}
                  </span>
                )}
              </div>
              {carrito.length > 0 && (
                <button
                  onClick={limpiarCarrito}
                  className="text-xs font-medium text-rose-600 hover:underline"
                >
                  Limpiar (F4)
                </button>
              )}
            </div>

            {carrito.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-center text-slate-400">
                <Barcode className="mb-3 h-12 w-12 opacity-30" />
                <p className="text-sm font-medium">Escanea o busca un producto para comenzar</p>
                <p className="mt-1 text-xs">El lector siempre mantiene el foco automático arriba</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">Producto</th>
                      <th className="px-3 py-2.5 text-center">Cantidad</th>
                      <th className="px-3 py-2.5 text-right">Precio</th>
                      <th className="px-3 py-2.5 text-right">Desc.</th>
                      <th className="px-4 py-2.5 text-right">Importe</th>
                      <th className="w-10 px-2 py-2.5" />
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {carrito.map((it) => {
                      const importe = Math.max(0, it.cantidad * it.precioUnitario - it.descuento);
                      return (
                        <tr key={it.varianteId} className="hover:bg-slate-50/60">
                          <td className="px-4 py-3">
                            <p className="font-semibold text-slate-900">{it.nombre}</p>
                            <p className="text-xs text-slate-500">
                              {it.sku} · {it.unidad}
                            </p>
                          </td>
                          <td className="px-3 py-3">
                            <div className="flex items-center justify-center gap-1.5">
                              <button
                                onClick={() =>
                                  setCarrito((prev) =>
                                    prev
                                      .map((p) =>
                                        p.varianteId === it.varianteId
                                          ? { ...p, cantidad: Math.max(0, p.cantidad - 1) }
                                          : p
                                      )
                                      .filter((p) => p.cantidad > 0)
                                  )
                                }
                                className="rounded-lg border border-slate-200 p-1 hover:bg-slate-100"
                              >
                                <Minus className="h-3.5 w-3.5" />
                              </button>
                              <input
                                type="number"
                                step="any"
                                min="0.001"
                                value={it.cantidad}
                                onChange={(e) => {
                                  const v = Number(e.target.value);
                                  if (v > 0) {
                                    setCarrito((prev) =>
                                      prev.map((p) =>
                                        p.varianteId === it.varianteId ? { ...p, cantidad: v } : p
                                      )
                                    );
                                  }
                                }}
                                className="w-14 rounded-lg border border-slate-200 py-1 text-center text-xs font-bold"
                              />
                              <button
                                onClick={() =>
                                  setCarrito((prev) =>
                                    prev.map((p) =>
                                      p.varianteId === it.varianteId
                                        ? { ...p, cantidad: p.cantidad + 1 }
                                        : p
                                    )
                                  )
                                }
                                className="rounded-lg border border-slate-200 p-1 hover:bg-slate-100"
                              >
                                <Plus className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </td>
                          <td className="px-3 py-3 text-right font-medium text-slate-700">
                            {formatMoney(it.precioUnitario)}
                          </td>
                          <td className="px-3 py-3 text-right">
                            <input
                              type="number"
                              step="0.01"
                              min="0"
                              value={it.descuento}
                              onChange={(e) => {
                                const v = Math.max(0, Number(e.target.value) || 0);
                                setCarrito((prev) =>
                                  prev.map((p) =>
                                    p.varianteId === it.varianteId ? { ...p, descuento: v } : p
                                  )
                                );
                              }}
                              className="w-16 rounded-lg border border-slate-200 px-1.5 py-1 text-right text-xs"
                            />
                          </td>
                          <td className="px-4 py-3 text-right font-bold text-slate-900">
                            {formatMoney(importe)}
                          </td>
                          <td className="px-2 py-3 text-right">
                            <button
                              onClick={() =>
                                setCarrito((prev) => prev.filter((p) => p.varianteId !== it.varianteId))
                              }
                              className="rounded-lg p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Columna derecha: Cliente + Total + Acciones rápidas */}
        <div className="flex flex-col gap-4 lg:col-span-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
              <UserCheck className="h-4 w-4 text-indigo-600" />
              Cliente (opcional / obligatorio para crédito)
            </label>
            <select
              value={clienteId ?? ''}
              onChange={(e) => setClienteId(e.target.value ? Number(e.target.value) : null)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            >
              <option value="">Público en General</option>
              {clientes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                  {c.permite_credito ? ` (Disp: ${formatMoney(c.credito_disponible)})` : ''}
                </option>
              ))}
            </select>
            {clienteSeleccionado && (
              <div className="mt-2.5 flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs">
                <span className="text-slate-600">
                  Saldo pendiente: <strong>{formatMoney(clienteSeleccionado.saldo_pendiente)}</strong>
                </span>
                <span className="text-emerald-700">
                  A favor: <strong>{formatMoney(clienteSeleccionado.saldo_a_favor)}</strong>
                </span>
              </div>
            )}

            <div className="mt-3">
              <label className="mb-1 block text-xs font-medium text-slate-600">Notas del ticket</label>
              <input
                type="text"
                value={notas}
                onChange={(e) => setNotas(e.target.value)}
                placeholder="Opcional..."
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
              />
            </div>
          </div>

          {/* Resumen de Total y Botones */}
          <div className="rounded-2xl border border-slate-200 bg-slate-900 p-5 text-white shadow-sm">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Total a Pagar
            </p>
            <p className="mt-1 text-4xl font-extrabold tracking-tight text-emerald-400">
              {formatMoney(totalCarrito)}
            </p>

            <button
              onClick={abrirModalCobro}
              disabled={carrito.length === 0}
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 py-3.5 text-base font-bold text-slate-950 shadow-lg shadow-emerald-500/20 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Banknote className="h-5 w-5" />
              Cobrar (F2)
            </button>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <button
                onClick={() => setModalAparcar(true)}
                disabled={carrito.length === 0 || !online}
                className="flex items-center justify-center gap-1.5 rounded-xl bg-slate-800 py-2.5 text-xs font-semibold text-slate-200 transition hover:bg-slate-700 disabled:opacity-40"
              >
                <PauseCircle className="h-4 w-4 text-amber-400" />
                Aparcar (F6)
              </button>
              <button
                onClick={cargarTicketsEnEspera}
                disabled={!online}
                className="flex items-center justify-center gap-1.5 rounded-xl bg-slate-800 py-2.5 text-xs font-semibold text-slate-200 transition hover:bg-slate-700 disabled:opacity-40"
              >
                <Clock className="h-4 w-4 text-sky-400" />
                En espera (F8)
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Modal de Cobro con Pagos Mixtos */}
      {modalCobro && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-xl rounded-2xl bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-lg font-bold text-slate-900">Cobrar Venta (Pagos Mixtos)</h2>
                <p className="text-xs text-slate-500">
                  Total a cubrir: <strong className="text-slate-900">{formatMoney(totalCarrito)}</strong>
                </p>
              </div>
              <button
                onClick={() => setModalCobro(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {errorCobro && (
              <div className="mb-3 rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">
                {errorCobro}
              </div>
            )}

            <div className="max-h-72 space-y-3 overflow-y-auto pr-1">
              {pagos.map((p, idx) => (
                <div key={p.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={p.metodo}
                      onChange={(e) => {
                        const metodo = e.target.value as PagoDraft['metodo'];
                        setPagos((prev) =>
                          prev.map((x) => (x.id === p.id ? { ...x, metodo } : x))
                        );
                      }}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold"
                    >
                      <option value="efectivo">Efectivo</option>
                      <option value="tarjeta">Tarjeta (Terminal)</option>
                      <option value="transferencia">Transferencia</option>
                      <option value="credito">Crédito / Fiado</option>
                    </select>

                    <div className="flex-1">
                      <input
                        type="number"
                        step="0.01"
                        min="0.01"
                        value={p.monto}
                        onChange={(e) =>
                          setPagos((prev) =>
                            prev.map((x) =>
                              x.id === p.id
                                ? { ...x, monto: e.target.value, montoRecibido: e.target.value }
                                : x
                            )
                          )
                        }
                        placeholder="Monto a aplicar"
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-bold"
                      />
                    </div>

                    {p.metodo === 'efectivo' && (
                      <div className="flex-1">
                        <input
                          type="number"
                          step="0.01"
                          min="0"
                          value={p.montoRecibido}
                          onChange={(e) =>
                            setPagos((prev) =>
                              prev.map((x) =>
                                x.id === p.id ? { ...x, montoRecibido: e.target.value } : x
                              )
                            )
                          }
                          placeholder="Recibido"
                          className="w-full rounded-lg border border-emerald-300 bg-white px-2.5 py-1.5 text-xs font-bold text-emerald-700"
                        />
                      </div>
                    )}

                    {(p.metodo === 'tarjeta' || p.metodo === 'transferencia') && (
                      <div className="flex-1">
                        <input
                          type="text"
                          value={p.referencia}
                          onChange={(e) =>
                            setPagos((prev) =>
                              prev.map((x) =>
                                x.id === p.id ? { ...x, referencia: e.target.value } : x
                              )
                            )
                          }
                          placeholder="Folio / Referencia"
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        />
                      </div>
                    )}

                    {pagos.length > 1 && (
                      <button
                        onClick={() => setPagos((prev) => prev.filter((x) => x.id !== p.id))}
                        className="rounded-lg p-1 text-slate-400 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>

                  {/* Botones rápidos de billetes para efectivo */}
                  {p.metodo === 'efectivo' && idx === 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {[50, 100, 200, 500, 1000].map((billete) => (
                        <button
                          key={billete}
                          type="button"
                          onClick={() =>
                            setPagos((prev) =>
                              prev.map((x) =>
                                x.id === p.id ? { ...x, montoRecibido: String(billete) } : x
                              )
                            )
                          }
                          className="rounded-lg bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 ring-1 ring-slate-200 hover:bg-indigo-50"
                        >
                          ${billete}
                        </button>
                      ))}
                      <button
                        type="button"
                        onClick={() =>
                          setPagos((prev) =>
                            prev.map((x) => (x.id === p.id ? { ...x, montoRecibido: x.monto } : x))
                          )
                        }
                        className="rounded-lg bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200"
                      >
                        Exacto
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>

            <button
              type="button"
              onClick={agregarMetodoPago}
              className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline"
            >
              <ArrowRightLeft className="h-3.5 w-3.5" />+ Agregar otro método (pago mixto)
            </button>

            <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-slate-100 p-3 text-center">
              <div>
                <p className="text-[11px] text-slate-500">Aplicado</p>
                <p className="text-sm font-bold text-slate-900">{formatMoney(sumaPagos)}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-500">Restante</p>
                <p
                  className={`text-sm font-bold ${
                    Math.abs(faltantePago) < 0.01 ? 'text-emerald-600' : 'text-rose-600'
                  }`}
                >
                  {formatMoney(faltantePago)}
                </p>
              </div>
              <div>
                <p className="text-[11px] text-slate-500">Cambio</p>
                <p className="text-sm font-bold text-indigo-700">{formatMoney(cambioCalculado)}</p>
              </div>
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                onClick={() => setModalCobro(false)}
                className="rounded-xl px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-100"
              >
                Cancelar (ESC)
              </button>
              <button
                onClick={confirmarCobro}
                disabled={procesandoCobro || Math.abs(faltantePago) > 0.009}
                className="flex items-center gap-2 rounded-xl bg-emerald-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <CreditCard className="h-4 w-4" />
                {procesandoCobro ? 'Procesando...' : online ? 'Confirmar Cobro' : 'Guardar Offline'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal Aparcar en Espera (F6) */}
      {modalAparcar && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={handleAparcarTicket} className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-slate-900">Aparcar Venta en Espera</h3>
            <p className="mt-1 text-xs text-slate-500">
              Guarda los productos escaneados sin descontar stock para cobrar al siguiente cliente.
            </p>
            <input
              type="text"
              autoFocus
              value={etiquetaEspera}
              onChange={(e) => setEtiquetaEspera(e.target.value)}
              placeholder="Ej. Señora blusa azul / Fue por cuadernos"
              className="mt-3 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModalAparcar(false)}
                className="rounded-xl px-4 py-2 text-xs text-slate-600 hover:bg-slate-100"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="rounded-xl bg-amber-500 px-4 py-2 text-xs font-bold text-white hover:bg-amber-600"
              >
                Aparcar Ticket
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Tickets en Espera (F8) */}
      {modalEspera && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                Tickets en Espera ({ticketsEnEspera.length})
              </h3>
              <button onClick={() => setModalEspera(false)} className="rounded-lg p-1 hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>
            {ticketsEnEspera.length === 0 ? (
              <p className="py-8 text-center text-sm text-slate-500">No hay tickets aparcados.</p>
            ) : (
              <div className="max-h-80 space-y-2 overflow-y-auto">
                {ticketsEnEspera.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between rounded-xl border border-slate-200 p-3"
                  >
                    <div>
                      <p className="text-sm font-bold text-slate-900">
                        {t.folio} · {t.etiqueta_espera || 'Sin etiqueta'}
                      </p>
                      <p className="text-xs text-slate-500">
                        {t.detalles.length} partidas · Total: <strong>{formatMoney(t.total)}</strong>
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => reanudarTicket(t)}
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        Reanudar
                      </button>
                      <button
                        onClick={() => descartarTicket(t.id)}
                        className="rounded-lg bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-100"
                      >
                        Descartar
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Modal Venta Completada + Impresión Ticket */}
      {ventaCompletada && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 text-center shadow-2xl">
            <CheckCircle2 className="mx-auto mb-3 h-14 w-14 text-emerald-500" />
            <h3 className="text-xl font-bold text-slate-900">
              {ventaCompletada.offline ? 'Venta Guardada Offline' : '¡Cobro Completado!'}
            </h3>
            <p className="mt-1 text-sm text-slate-500">Folio: {ventaCompletada.folio}</p>

            <div className="my-5 grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-4">
              <div>
                <p className="text-xs text-slate-500">Total</p>
                <p className="text-lg font-bold text-slate-900">
                  {formatMoney(ventaCompletada.total)}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Cambio a entregar</p>
                <p className="text-lg font-bold text-emerald-600">
                  {formatMoney(ventaCompletada.cambio)}
                </p>
              </div>
            </div>

            {ventaCompletada.offline ? (
              <p className="mb-4 text-xs text-amber-700">
                Se sincronizará automáticamente con el servidor en cuanto regrese la conexión.
              </p>
            ) : (
              ventaCompletada.id && (
                <div className="mb-4 flex justify-center gap-2">
                  <button
                    onClick={() => abrirTicketPdf(ventaCompletada.id!, 80)}
                    className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    <Printer className="h-4 w-4" />
                    PDF 80mm
                  </button>
                  <button
                    onClick={() => abrirTicketPdf(ventaCompletada.id!, 58)}
                    className="flex items-center gap-1.5 rounded-xl bg-slate-100 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-200"
                  >
                    PDF 58mm
                  </button>
                  <button
                    onClick={() => setTicketModalId(ventaCompletada.id)}
                    className="rounded-xl bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-200"
                  >
                    ESC/POS
                  </button>
                </div>
              )
            )}

            <button
              onClick={() => {
                setVentaCompletada(null);
                enfocarEscaner();
              }}
              className="w-full rounded-xl bg-slate-900 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Siguiente cliente (ESC)
            </button>
          </div>
        </div>
      )}

      {ticketModalId && (
        <TicketModal ventaId={ticketModalId} onClose={() => setTicketModalId(null)} />
      )}
    </AppShell>
  );
}
