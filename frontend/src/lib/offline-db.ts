/**
 * Capa Offline-First con IndexedDB para el POS:
 * - Caché local del catálogo de productos/variantes (sincronización incremental delta).
 * - Cola persistente de ventas realizadas sin internet (idempotentes vía client_uuid).
 */
import { apiRequest } from './api';
import type { CatalogoSyncItem } from './types';

const DB_NAME = 'pos_django_offline_v1';
const DB_VERSION = 1;
const STORE_CATALOGO = 'catalogo';
const STORE_COLA_VENTAS = 'cola_ventas';
const STORE_META = 'meta';

export interface VentaOfflineEncolada {
  client_uuid: string;
  sucursal_id: number | null;
  cliente: number | null;
  notas: string;
  fecha_venta_cliente: string;
  total_estimado: number;
  detalles: {
    variante: number;
    nombre: string;
    sku: string;
    cantidad: string;
    precio_unitario: string;
    descuento: string;
  }[];
  pagos: {
    metodo: 'efectivo' | 'tarjeta' | 'transferencia' | 'credito';
    monto: string;
    monto_recibido?: string;
    referencia?: string;
  }[];
  estado_sync: 'pendiente' | 'error';
  ultimo_error?: string;
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof window === 'undefined' || !('indexedDB' in window)) {
      reject(new Error('IndexedDB no está disponible en este entorno.'));
      return;
    }
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_CATALOGO)) {
        const store = db.createObjectStore(STORE_CATALOGO, { keyPath: 'id' });
        store.createIndex('codigo_barras', 'codigo_barras', { unique: false });
        store.createIndex('sku', 'sku', { unique: false });
      }
      if (!db.objectStoreNames.contains(STORE_COLA_VENTAS)) {
        db.createObjectStore(STORE_COLA_VENTAS, { keyPath: 'client_uuid' });
      }
      if (!db.objectStoreNames.contains(STORE_META)) {
        db.createObjectStore(STORE_META, { keyPath: 'key' });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function getMeta(key: string): Promise<string | null> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_META, 'readonly');
    const req = tx.objectStore(STORE_META).get(key);
    req.onsuccess = () => resolve(req.result?.value ?? null);
    req.onerror = () => reject(req.error);
  });
}

async function setMeta(key: string, value: string): Promise<void> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_META, 'readwrite');
    tx.objectStore(STORE_META).put({ key, value });
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function sincronizarCatalogoOffline(
  sucursalId: number | null,
  forzarCompleto = false
): Promise<{ total: number; fullSync: boolean }> {
  const metaKey = `sync_catalogo_suc_${sucursalId ?? 'default'}`;
  const desde = forzarCompleto ? null : await getMeta(metaKey);
  const query = desde ? `?desde=${encodeURIComponent(desde)}` : '';

  const resp = await apiRequest<{
    server_time: string;
    full_sync: boolean;
    total: number;
    items: CatalogoSyncItem[];
  }>(`/catalogo/sync/${query}`);

  const db = await openDB();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_CATALOGO, 'readwrite');
    const store = tx.objectStore(STORE_CATALOGO);
    if (resp.full_sync) {
      store.clear();
    }
    for (const item of resp.items) {
      if (item.activo) {
        store.put(item);
      } else {
        store.delete(item.id);
      }
    }
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });

  await setMeta(metaKey, resp.server_time);
  return { total: resp.total, fullSync: resp.full_sync };
}

export async function obtenerCatalogoLocal(): Promise<CatalogoSyncItem[]> {
  try {
    const db = await openDB();
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_CATALOGO, 'readonly');
      const req = tx.objectStore(STORE_CATALOGO).getAll();
      req.onsuccess = () => resolve((req.result as CatalogoSyncItem[]) || []);
      req.onerror = () => reject(req.error);
    });
  } catch {
    return [];
  }
}

export async function buscarEnCatalogoLocal(
  q: string
): Promise<{ matchExacto: boolean; resultados: CatalogoSyncItem[] }> {
  const query = q.trim().toLowerCase();
  if (!query) return { matchExacto: false, resultados: [] };

  const items = await obtenerCatalogoLocal();
  const activos = items.filter((i) => i.activo);

  const exacto = activos.find(
    (i) =>
      (i.codigo_barras && i.codigo_barras.toLowerCase() === query) ||
      i.sku.toLowerCase() === query
  );
  if (exacto) {
    return { matchExacto: true, resultados: [exacto] };
  }

  const parciales = activos
    .filter(
      (i) =>
        i.nombre_completo.toLowerCase().includes(query) ||
        i.sku.toLowerCase().includes(query) ||
        (i.codigo_barras && i.codigo_barras.toLowerCase().includes(query))
    )
    .slice(0, 20);

  return { matchExacto: false, resultados: parciales };
}

export async function encolarVentaOffline(venta: VentaOfflineEncolada): Promise<void> {
  const db = await openDB();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_COLA_VENTAS, 'readwrite');
    tx.objectStore(STORE_COLA_VENTAS).put(venta);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function listarColaVentasOffline(): Promise<VentaOfflineEncolada[]> {
  try {
    const db = await openDB();
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_COLA_VENTAS, 'readonly');
      const req = tx.objectStore(STORE_COLA_VENTAS).getAll();
      req.onsuccess = () => resolve((req.result as VentaOfflineEncolada[]) || []);
      req.onerror = () => reject(req.error);
    });
  } catch {
    return [];
  }
}

export async function sincronizarColaVentas(): Promise<{
  sincronizadas: number;
  errores: number;
}> {
  const cola = await listarColaVentasOffline();
  if (cola.length === 0) return { sincronizadas: 0, errores: 0 };

  const payload = {
    ventas: cola.map((v) => ({
      client_uuid: v.client_uuid,
      cliente: v.cliente,
      notas: v.notas,
      creada_offline: true,
      fecha_venta_cliente: v.fecha_venta_cliente,
      detalles: v.detalles.map((d) => ({
        variante: d.variante,
        cantidad: d.cantidad,
        precio_unitario: d.precio_unitario,
        descuento: d.descuento,
      })),
      pagos: v.pagos,
    })),
  };

  const resp = await apiRequest<{
    procesadas: number;
    resultados: {
      client_uuid?: string;
      status: 'creada' | 'ya_existia' | 'error';
      errores?: unknown;
    }[];
  }>('/ventas/sync-offline/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

  const db = await openDB();
  let sincronizadas = 0;
  let errores = 0;

  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_COLA_VENTAS, 'readwrite');
    const store = tx.objectStore(STORE_COLA_VENTAS);
    for (const r of resp.resultados) {
      if (!r.client_uuid) continue;
      if (r.status === 'creada' || r.status === 'ya_existia') {
        store.delete(r.client_uuid);
        sincronizadas++;
      } else {
        errores++;
        const original = cola.find((c) => c.client_uuid === r.client_uuid);
        if (original) {
          store.put({
            ...original,
            estado_sync: 'error',
            ultimo_error: JSON.stringify(r.errores),
          });
        }
      }
    }
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });

  return { sincronizadas, errores };
}
