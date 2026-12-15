"""Generación de tickets térmicos (58mm / 80mm) en JSON, ESC/POS y PDF limpio."""
import base64
import io
import textwrap
from django.utils import timezone
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .models import Venta

# Comandos estándar ESC/POS
ESC_INIT = b'\x1b\x40'
ESC_ALIGN_LEFT = b'\x1b\x61\x00'
ESC_ALIGN_CENTER = b'\x1b\x61\x01'
ESC_ALIGN_RIGHT = b'\x1b\x61\x02'
ESC_BOLD_ON = b'\x1b\x45\x01'
ESC_BOLD_OFF = b'\x1b\x45\x00'
ESC_DOUBLE_ON = b'\x1d\x21\x11'
ESC_DOUBLE_OFF = b'\x1d\x21\x00'
GS_CUT_PARTIAL = b'\x1d\x56\x42\x00'


def _resolver_ancho_mm(venta: Venta, ancho_mm: int | None = None) -> int:
    if ancho_mm in (58, 80):
        return ancho_mm
    cfg = venta.tenant.configuracion_ticket or {}
    ancho_cfg = cfg.get('ancho_papel_mm', 80)
    return 58 if ancho_cfg == 58 else 80


def construir_datos_ticket(venta: Venta, ancho_mm: int | None = None) -> dict:
    """Construye diccionario estructurado con todos los datos del ticket."""
    tenant = venta.tenant
    sucursal = venta.sucursal
    cfg = tenant.configuracion_ticket or {}
    ancho = _resolver_ancho_mm(venta, ancho_mm)
    fecha_local = timezone.localtime(venta.fecha_venta_cliente)

    partidas = [
        {
            'sku': det.sku_snapshot,
            'nombre': det.nombre_producto_snapshot,
            'cantidad': f'{det.cantidad:.3f}'.rstrip('0').rstrip('.'),
            'unidad': det.unidad_medida_snapshot,
            'precio_unitario': f'{det.precio_unitario:.2f}',
            'descuento': f'{det.descuento:.2f}',
            'total_linea': f'{det.total_linea:.2f}',
        }
        for det in venta.detalles.all()
    ]

    pagos = [
        {
            'metodo': p.get_metodo_display(),
            'metodo_codigo': p.metodo,
            'monto': f'{p.monto:.2f}',
            'monto_recibido': f'{p.monto_recibido:.2f}' if p.monto_recibido is not None else f'{p.monto:.2f}',
            'cambio': f'{p.cambio:.2f}',
            'referencia': p.referencia,
        }
        for p in venta.pagos.all()
    ]

    return {
        'ancho_papel_mm': ancho,
        'negocio': {
            'nombre': tenant.nombre,
            'razon_social': tenant.razon_social,
            'rfc': tenant.rfc if cfg.get('mostrar_rfc', True) else '',
            'telefono': sucursal.telefono or tenant.telefono,
            'email': tenant.email,
            'sucursal': sucursal.nombre,
            'direccion': sucursal.direccion,
            'logo_url': cfg.get('logo_url', ''),
            'encabezado': cfg.get('encabezado', ''),
            'pie_pagina': cfg.get('pie_pagina', '¡Gracias por su compra!'),
            'politicas_devolucion': cfg.get('politicas_devolucion', ''),
            'mostrar_iva_desglosado': cfg.get('mostrar_iva_desglosado', True),
        },
        'venta': {
            'id': venta.id,
            'folio': venta.folio,
            'estado': venta.estado,
            'fecha': fecha_local.strftime('%d/%m/%Y %H:%M:%S'),
            'cajero': venta.cajero.nombre_completo,
            'cliente': venta.cliente.nombre if venta.cliente_id else 'Público en General',
            'subtotal': f'{venta.subtotal:.2f}',
            'descuento_total': f'{venta.descuento_total:.2f}',
            'iva_total': f'{venta.iva_total:.2f}',
            'ieps_total': f'{venta.ieps_total:.2f}',
            'total': f'{venta.total:.2f}',
            'monto_pagado': f'{venta.monto_pagado:.2f}',
            'cambio_entregado': f'{venta.cambio_entregado:.2f}',
        },
        'partidas': partidas,
        'pagos': pagos,
    }


def _linea_par(izq: str, der: str, columnas: int) -> str:
    espacio = max(1, columnas - len(izq) - len(der))
    if len(izq) + len(der) + 1 > columnas:
        izq = izq[: max(1, columnas - len(der) - 1)]
        espacio = 1
    return f'{izq}{" " * espacio}{der}'


def generar_escpos_ticket(venta: Venta, ancho_mm: int | None = None) -> dict:
    """Genera representación de texto plano y comandos ESC/POS en base64 (58mm=32 cols, 80mm=48 cols)."""
    datos = construir_datos_ticket(venta, ancho_mm=ancho_mm)
    ancho = datos['ancho_papel_mm']
    cols = 32 if ancho == 58 else 48
    sep = '-' * cols

    neg = datos['negocio']
    vta = datos['venta']

    lineas_texto: list[str] = []
    buf = bytearray()
    buf.extend(ESC_INIT)

    def _add_center(text: str, bold: bool = False, double: bool = False):
        if not text:
            return
        buf.extend(ESC_ALIGN_CENTER)
        if bold:
            buf.extend(ESC_BOLD_ON)
        if double:
            buf.extend(ESC_DOUBLE_ON)
        for wrapped in textwrap.wrap(text, width=cols // 2 if double else cols):
            lineas_texto.append(wrapped.center(cols))
            buf.extend((wrapped + '\n').encode('cp437', errors='replace'))
        if double:
            buf.extend(ESC_DOUBLE_OFF)
        if bold:
            buf.extend(ESC_BOLD_OFF)

    def _add_left(text: str, bold: bool = False):
        buf.extend(ESC_ALIGN_LEFT)
        if bold:
            buf.extend(ESC_BOLD_ON)
        for wrapped in textwrap.wrap(text, width=cols) or ['']:
            lineas_texto.append(wrapped)
            buf.extend((wrapped + '\n').encode('cp437', errors='replace'))
        if bold:
            buf.extend(ESC_BOLD_OFF)

    # Encabezado
    _add_center(neg['nombre'], bold=True, double=True)
    if neg['razon_social']:
        _add_center(neg['razon_social'])
    if neg['rfc']:
        _add_center(f"RFC: {neg['rfc']}")
    _add_center(neg['sucursal'], bold=True)
    if neg['direccion']:
        _add_center(neg['direccion'])
    if neg['telefono']:
        _add_center(f"Tel: {neg['telefono']}")
    if neg['encabezado']:
        _add_center(neg['encabezado'])

    _add_left(sep)
    _add_left(_linea_par(f"Folio: {vta['folio']}", vta['estado'].upper(), cols), bold=True)
    _add_left(f"Fecha:   {vta['fecha']}")
    _add_left(f"Cajero:  {vta['cajero']}")
    _add_left(f"Cliente: {vta['cliente']}")
    _add_left(sep)

    # Partidas
    _add_left(_linea_par('CANT  PRODUCTO', 'IMPORTE', cols), bold=True)
    for p in datos['partidas']:
        _add_left(p['nombre'])
        detalle_izq = f"  {p['cantidad']} {p['unidad']} x ${p['precio_unitario']}"
        _add_left(_linea_par(detalle_izq, f"${p['total_linea']}", cols))

    _add_left(sep)

    # Totales
    if neg['mostrar_iva_desglosado']:
        _add_left(_linea_par('Subtotal:', f"${vta['subtotal']}", cols))
        if vta['descuento_total'] != '0.00':
            _add_left(_linea_par('Descuento:', f"-${vta['descuento_total']}", cols))
        _add_left(_linea_par('IVA:', f"${vta['iva_total']}", cols))
        if vta['ieps_total'] != '0.00':
            _add_left(_linea_par('IEPS:', f"${vta['ieps_total']}", cols))

    _add_left(_linea_par('TOTAL:', f"${vta['total']}", cols), bold=True)
    _add_left(sep)

    # Pagos
    for pago in datos['pagos']:
        _add_left(_linea_par(f"Pago {pago['metodo']}:", f"${pago['monto']}", cols))
        if pago['referencia']:
            _add_left(f"  Ref: {pago['referencia']}")
    if vta['cambio_entregado'] != '0.00':
        _add_left(_linea_par('Cambio:', f"${vta['cambio_entregado']}", cols), bold=True)

    _add_left(sep)
    if neg['politicas_devolucion']:
        _add_center(neg['politicas_devolucion'])
    if neg['pie_pagina']:
        _add_center(neg['pie_pagina'], bold=True)

    buf.extend(b'\n\n\n')
    buf.extend(GS_CUT_PARTIAL)

    return {
        'datos': datos,
        'columnas': cols,
        'texto_plano': '\n'.join(lineas_texto),
        'escpos_base64': base64.b64encode(bytes(buf)).decode('ascii'),
    }


def generar_pdf_ticket(venta: Venta, ancho_mm: int | None = None) -> bytes:
    """Genera un PDF limpio exactamente al ancho del rollo térmico (58mm u 80mm)."""
    escpos_data = generar_escpos_ticket(venta, ancho_mm=ancho_mm)
    ancho = escpos_data['datos']['ancho_papel_mm']
    lineas = escpos_data['texto_plano'].splitlines()

    font_size = 7.5 if ancho == 58 else 8.5
    line_height = font_size * 1.35
    margen_x = 3 * mm
    margen_y = 6 * mm

    page_width = ancho * mm
    page_height = max(80 * mm, (len(lineas) * line_height) + (margen_y * 2))

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(page_width, page_height))
    pdf.setTitle(f'Ticket {venta.folio}')
    pdf.setFont('Courier', font_size)

    y = page_height - margen_y - font_size
    for linea in lineas:
        pdf.drawString(margen_x, y, linea)
        y -= line_height

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
