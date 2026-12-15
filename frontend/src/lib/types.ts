export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Usuario {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  nombre_completo: string;
  email: string;
  tenant: number | null;
  tenant_nombre?: string | null;
  sucursal_predeterminada: number | null;
  sucursal_predeterminada_nombre?: string | null;
  sucursales_permitidas: number[];
  rol: 'admin' | 'encargado' | 'cajero';
  rol_rbac: number | null;
  rol_rbac_nombre: string | null;
  telefono: string;
  is_active: boolean;
  tiene_pin: boolean;
  permisos: string[];
  date_joined: string;
  last_login: string | null;
}

export interface Permiso {
  id: number;
  codigo: string;
  modulo: string;
  nombre: string;
  descripcion: string;
}

export interface Rol {
  id: number;
  tenant: number | null;
  codigo: string;
  nombre: string;
  descripcion: string;
  es_sistema: boolean;
  activo: boolean;
  permisos_codigos: string[];
}

export interface PermisoOverride {
  id: number;
  usuario: number;
  permiso_codigo: string;
  sucursal: number | null;
  tipo: 'permitir' | 'denegar';
}

export interface ConfiguracionTicket {
  ancho_papel_mm: 58 | 80;
  logo_url: string;
  encabezado: string;
  pie_pagina: string;
  politicas_devolucion: string;
  mostrar_rfc: boolean;
  mostrar_iva_desglosado: boolean;
}

export interface Tenant {
  id: number;
  nombre: string;
  razon_social: string;
  rfc: string;
  email: string;
  telefono: string;
  plan: string;
  configuracion_ticket: ConfiguracionTicket;
  activo: boolean;
}

export interface Sucursal {
  id: number;
  tenant: number;
  nombre: string;
  codigo: string;
  direccion: string;
  telefono: string;
  es_matriz: boolean;
  activo: boolean;
}

export interface Cliente {
  id: number;
  nombre: string;
  email: string;
  telefono: string;
  rfc: string;
  direccion: string;
  permite_credito: boolean;
  limite_credito: string;
  saldo_pendiente: string;
  saldo_a_favor: string;
  credito_disponible: string;
  notas: string;
  activo: boolean;
  registro: string;
}

export interface AbonoCliente {
  id: number;
  folio: string;
  cliente: number;
  cliente_nombre: string;
  usuario_username: string;
  metodo: 'efectivo' | 'tarjeta' | 'transferencia';
  monto: string;
  saldo_anterior: string;
  saldo_nuevo: string;
  referencia: string;
  notas: string;
  creado_en: string;
}

export interface Categoria {
  id: number;
  nombre: string;
  descripcion: string;
  padre: number | null;
  activo: boolean;
}

export interface VarianteProducto {
  id: number;
  producto: number;
  producto_nombre: string;
  nombre_variante: string;
  nombre_completo: string;
  unidad_medida: string;
  es_servicio: boolean;
  atributos: Record<string, string>;
  sku: string;
  codigo_barras: string;
  precio_compra?: string;
  precio_venta: string;
  precio_efectivo: string;
  tasa_iva: string;
  tasa_ieps: string;
  precio_incluye_impuestos: boolean;
  precio_sin_impuestos: string;
  utilidad_unitaria?: string;
  margen_porcentaje?: string;
  stock_sucursal: string;
  stock_minimo_sucursal: string;
  bajo_stock: boolean;
  activo: boolean;
}

export interface Producto {
  id: number;
  nombre: string;
  descripcion: string;
  categoria: number | null;
  categoria_nombre: string | null;
  unidad_medida: string;
  es_servicio: boolean;
  maneja_variantes: boolean;
  imagen_url: string;
  variantes: VarianteProducto[];
  activo: boolean;
}

export interface CatalogoSyncItem {
  id: number;
  producto_id: number;
  nombre: string;
  nombre_variante: string;
  nombre_completo: string;
  categoria_id: number | null;
  categoria_nombre: string | null;
  unidad_medida: string;
  es_servicio: boolean;
  atributos: Record<string, string>;
  sku: string;
  codigo_barras: string;
  precio_venta: string;
  tasa_iva: string;
  tasa_ieps: string;
  precio_incluye_impuestos: boolean;
  stock_actual: string;
  stock_minimo: string;
  activo: boolean;
  actualizado_en: string;
}

export interface AlertaStock {
  variante_id: number;
  sku: string;
  codigo_barras: string;
  nombre: string;
  stock_actual: string;
  stock_minimo: string;
  faltante: string;
}

export interface MovimientoKardex {
  id: number;
  variante: number;
  variante_sku: string;
  variante_nombre: string;
  tipo: string;
  es_entrada: boolean;
  cantidad: string;
  stock_anterior: string;
  stock_nuevo: string;
  costo_unitario: string;
  motivo: string;
  referencia_tipo: string;
  referencia_id: number | null;
  usuario_username: string;
  creado_en: string;
}

export interface Proveedor {
  id: number;
  nombre: string;
  razon_social: string;
  rfc: string;
  contacto: string;
  telefono: string;
  email: string;
  dias_credito: number;
  activo: boolean;
}

export interface Compra {
  id: number;
  folio: string;
  numero_factura: string;
  proveedor: number;
  proveedor_nombre: string;
  usuario_username: string;
  estado: 'borrador' | 'confirmada' | 'cancelada';
  fecha_compra: string;
  subtotal: string;
  impuestos: string;
  total: string;
  notas: string;
  motivo_cancelacion: string;
  detalles: {
    id: number;
    variante: number;
    variante_sku: string;
    variante_nombre: string;
    cantidad: string;
    costo_unitario: string;
    subtotal: string;
  }[];
}

export interface Caja {
  id: number;
  nombre: string;
  codigo: string;
  descripcion: string;
  activo: boolean;
}

export interface TurnoCaja {
  id: number;
  sucursal: number;
  caja: number;
  caja_nombre: string;
  caja_codigo: string;
  usuario: number;
  usuario_username: string;
  cerrado_por_username: string | null;
  estado: 'abierto' | 'cerrado';
  fondo_inicial: string;
  fecha_apertura: string;
  fecha_cierre: string | null;
  notas_apertura: string;
  notas_cierre: string;
  total_ventas_efectivo?: string;
  total_ventas_tarjeta?: string;
  total_ventas_transferencia?: string;
  total_ventas_credito?: string;
  total_entradas_efectivo?: string;
  total_salidas_efectivo?: string;
  total_reembolsos_efectivo?: string;
  efectivo_esperado?: string;
  efectivo_contado: string | null;
  diferencia_efectivo?: string | null;
}

export interface MovimientoEfectivo {
  id: number;
  turno: number;
  tipo: 'entrada' | 'salida';
  monto: string;
  motivo: string;
  usuario_username: string;
  creado_en: string;
}

export interface DetalleVenta {
  id: number;
  variante: number;
  nombre_producto_snapshot: string;
  sku_snapshot: string;
  unidad_medida_snapshot: string;
  cantidad: string;
  precio_unitario: string;
  costo_unitario?: string;
  descuento: string;
  subtotal_sin_impuestos: string;
  iva_monto: string;
  ieps_monto: string;
  total_linea: string;
  utilidad_linea?: string;
}

export interface PagoVenta {
  id: number;
  metodo: 'efectivo' | 'tarjeta' | 'transferencia' | 'credito';
  monto: string;
  monto_recibido: string | null;
  cambio: string;
  referencia: string;
}

export interface Venta {
  id: number;
  client_uuid: string;
  folio: string;
  sucursal: number;
  sucursal_nombre: string;
  turno: number | null;
  cajero: number;
  cajero_username: string;
  cliente: number | null;
  cliente_nombre: string | null;
  estado: 'en_espera' | 'completada' | 'cancelada' | 'devuelta_parcial' | 'devuelta';
  etiqueta_espera: string;
  subtotal: string;
  descuento_total: string;
  iva_total: string;
  ieps_total: string;
  total: string;
  costo_total?: string;
  utilidad_bruta?: string;
  monto_pagado: string;
  cambio_entregado: string;
  saldo_credito: string;
  creada_offline: boolean;
  fecha_venta_cliente: string;
  notas: string;
  motivo_cancelacion: string;
  detalles: DetalleVenta[];
  pagos: PagoVenta[];
}

export interface TicketPayload {
  columnas: number;
  texto_plano: string;
  escpos_base64: string;
  datos: {
    ancho_papel_mm: number;
    venta: { folio: string; total: string };
  };
}

export interface DashboardData {
  periodo: { desde: string; hasta: string };
  sucursal_id: number | null;
  resumen: {
    numero_tickets: number;
    ventas_brutas: string;
    devoluciones_total: string;
    ventas_netas: string;
    ticket_promedio: string;
    subtotal_sin_impuestos: string;
    iva_total: string;
    ieps_total: string;
    costo_vendido?: string;
    utilidad_bruta_estimada?: string;
    margen_bruto_porcentaje?: string;
  };
  por_metodo_pago: { metodo: string; total: string; operaciones: number }[];
  top_productos: {
    variante_id: number;
    sku: string;
    nombre: string;
    unidades_vendidas: string;
    ingresos_totales: string;
    utilidad_estimada?: string;
  }[];
  horas_pico: {
    hora_pico: { hora: number; etiqueta: string; tickets: number; total: string } | null;
    por_hora: { hora: number; etiqueta: string; tickets: number; total: string }[];
  };
  alertas: {
    productos_bajo_stock: number;
    tickets_en_espera: number;
    clientes_con_saldo: number;
    cuentas_por_cobrar_total: string;
  };
}
