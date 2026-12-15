from datetime import datetime, time
from decimal import Decimal, ROUND_HALF_UP
from django.db.models import Count, F, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from catalogo.models import InventarioSucursal
from clientes.models import Cliente
from core.utils import obtener_sucursal_request
from usuarios.permissions import requiere_permiso
from ventas.models import DetalleVenta, Devolucion, PagoVenta, Venta


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


class DashboardOperativoView(APIView):
    """
    Dashboard operativo del POS:
    - Ventas del día/rango, devoluciones, ticket promedio y desglose por método de pago.
    - Top productos más vendidos (unidades e ingresos).
    - Horas pico (agrupado por hora local).
    - Utilidad bruta y margen real (protegido por el permiso granular `reportes.ver_utilidad`).
    - Alertas operativas: productos bajo stock, tickets en espera y cartera por cobrar.
    """

    permission_classes = [requiere_permiso('reportes.ver_dashboard')]

    def get(self, request):
        tz = timezone.get_current_timezone()
        hoy = timezone.localdate()

        desde_str = request.query_params.get('desde')
        hasta_str = request.query_params.get('hasta')

        fecha_desde = parse_date(desde_str) if desde_str else hoy
        fecha_hasta = parse_date(hasta_str) if hasta_str else fecha_desde

        if not fecha_desde or not fecha_hasta:
            raise ValidationError(
                {'fecha': 'Formato inválido. Usa YYYY-MM-DD para desde y hasta.'}
            )
        if fecha_desde > fecha_hasta:
            raise ValidationError({'fecha': 'La fecha desde no puede ser mayor que hasta.'})

        inicio_dt = timezone.make_aware(datetime.combine(fecha_desde, time.min), tz)
        fin_dt = timezone.make_aware(datetime.combine(fecha_hasta, time.max), tz)

        todas_sucursales = request.query_params.get('todas_sucursales', '').lower() in (
            'true', '1', 'yes'
        )
        sucursal = None if todas_sucursales else obtener_sucursal_request(request, requerida=False)

        user = request.user
        puede_ver_utilidad = user.is_superuser or user.tiene_permiso(
            'reportes.ver_utilidad', sucursal=sucursal
        )

        estados_validos = [
            Venta.Estado.COMPLETADA,
            Venta.Estado.DEVUELTA_PARCIAL,
            Venta.Estado.DEVUELTA,
        ]
        ventas_qs = Venta.objects.filter(
            estado__in=estados_validos,
            fecha_venta_cliente__range=(inicio_dt, fin_dt),
        )
        devoluciones_qs = Devolucion.objects.filter(creado_en__range=(inicio_dt, fin_dt))
        espera_qs = Venta.objects.filter(estado=Venta.Estado.EN_ESPERA)
        inv_qs = InventarioSucursal.objects.filter(
            activo=True,
            variante__activo=True,
            variante__producto__activo=True,
            variante__producto__es_servicio=False,
            stock_actual__lte=F('stock_minimo'),
        )
        clientes_qs = Cliente.objects.filter(activo=True, saldo_pendiente__gt=0)

        if user.tenant_id:
            ventas_qs = ventas_qs.filter(tenant_id=user.tenant_id)
            devoluciones_qs = devoluciones_qs.filter(tenant_id=user.tenant_id)
            espera_qs = espera_qs.filter(tenant_id=user.tenant_id)
            inv_qs = inv_qs.filter(tenant_id=user.tenant_id)
            clientes_qs = clientes_qs.filter(tenant_id=user.tenant_id)

        if sucursal:
            ventas_qs = ventas_qs.filter(sucursal=sucursal)
            devoluciones_qs = devoluciones_qs.filter(sucursal=sucursal)
            espera_qs = espera_qs.filter(sucursal=sucursal)
            inv_qs = inv_qs.filter(sucursal=sucursal)

        agg = ventas_qs.aggregate(
            num_tickets=Count('id'),
            ventas_brutas=Sum('total'),
            subtotal_sin_impuestos=Sum('subtotal'),
            iva_total=Sum('iva_total'),
            ieps_total=Sum('ieps_total'),
            costo_total=Sum('costo_total'),
            utilidad_bruta=Sum('utilidad_bruta'),
        )

        num_tickets = agg['num_tickets'] or 0
        ventas_brutas = _q2(agg['ventas_brutas'] or Decimal('0.00'))
        subtotal_sin_imp = _q2(agg['subtotal_sin_impuestos'] or Decimal('0.00'))
        devoluciones_total = _q2(
            devoluciones_qs.aggregate(total=Sum('total_devuelto'))['total'] or Decimal('0.00')
        )
        ventas_netas = _q2(ventas_brutas - devoluciones_total)
        ticket_promedio = (
            _q2(ventas_brutas / Decimal(num_tickets)) if num_tickets > 0 else Decimal('0.00')
        )

        # Desglose por método de pago
        pagos_agg = (
            PagoVenta.objects.filter(venta__in=ventas_qs)
            .values('metodo')
            .annotate(total=Sum('monto'), cantidad=Count('id'))
            .order_by('-total')
        )
        por_metodo_pago = [
            {
                'metodo': row['metodo'],
                'total': str(_q2(row['total'] or Decimal('0.00'))),
                'operaciones': row['cantidad'],
            }
            for row in pagos_agg
        ]

        # Top 10 productos más vendidos
        limite_top = min(int(request.query_params.get('top', 10) or 10), 50)
        detalles_qs = DetalleVenta.objects.filter(venta__in=ventas_qs)
        top_raw = (
            detalles_qs.values('variante_id', 'sku_snapshot', 'nombre_producto_snapshot')
            .annotate(
                unidades_vendidas=Sum('cantidad'),
                ingresos_totales=Sum('total_linea'),
                utilidad_total=Sum('utilidad_linea'),
            )
            .order_by('-ingresos_totales')[:limite_top]
        )
        top_productos = []
        for row in top_raw:
            item = {
                'variante_id': row['variante_id'],
                'sku': row['sku_snapshot'],
                'nombre': row['nombre_producto_snapshot'],
                'unidades_vendidas': str(row['unidades_vendidas'] or Decimal('0.000')),
                'ingresos_totales': str(_q2(row['ingresos_totales'] or Decimal('0.00'))),
            }
            if puede_ver_utilidad:
                item['utilidad_estimada'] = str(_q2(row['utilidad_total'] or Decimal('0.00')))
            top_productos.append(item)

        # Horas pico en zona horaria local
        horas_map: dict[int, dict] = {}
        for fecha_vta, total_vta in ventas_qs.values_list('fecha_venta_cliente', 'total'):
            hora_local = timezone.localtime(fecha_vta, tz).hour
            bucket = horas_map.setdefault(
                hora_local, {'hora': hora_local, 'etiqueta': f'{hora_local:02d}:00', 'tickets': 0, 'total': Decimal('0.00')}
            )
            bucket['tickets'] += 1
            bucket['total'] += total_vta or Decimal('0.00')

        ventas_por_hora = [
            {
                'hora': b['hora'],
                'etiqueta': b['etiqueta'],
                'tickets': b['tickets'],
                'total': str(_q2(b['total'])),
            }
            for b in sorted(horas_map.values(), key=lambda x: x['hora'])
        ]
        hora_pico = (
            max(ventas_por_hora, key=lambda x: (Decimal(x['total']), x['tickets']))
            if ventas_por_hora
            else None
        )

        # Alertas operativas
        cartera_total = _q2(
            clientes_qs.aggregate(total=Sum('saldo_pendiente'))['total'] or Decimal('0.00')
        )

        resumen = {
            'numero_tickets': num_tickets,
            'ventas_brutas': str(ventas_brutas),
            'devoluciones_total': str(devoluciones_total),
            'ventas_netas': str(ventas_netas),
            'ticket_promedio': str(ticket_promedio),
            'subtotal_sin_impuestos': str(subtotal_sin_imp),
            'iva_total': str(_q2(agg['iva_total'] or Decimal('0.00'))),
            'ieps_total': str(_q2(agg['ieps_total'] or Decimal('0.00'))),
        }

        if puede_ver_utilidad:
            costo_total = _q2(agg['costo_total'] or Decimal('0.00'))
            utilidad_bruta = _q2(agg['utilidad_bruta'] or Decimal('0.00'))
            margen = (
                _q2((utilidad_bruta / subtotal_sin_imp) * Decimal('100'))
                if subtotal_sin_imp > Decimal('0.00')
                else Decimal('0.00')
            )
            resumen['costo_vendido'] = str(costo_total)
            resumen['utilidad_bruta_estimada'] = str(utilidad_bruta)
            resumen['margen_bruto_porcentaje'] = str(margen)

        return Response(
            {
                'periodo': {
                    'desde': fecha_desde.isoformat(),
                    'hasta': fecha_hasta.isoformat(),
                },
                'sucursal_id': sucursal.id if sucursal else None,
                'resumen': resumen,
                'por_metodo_pago': por_metodo_pago,
                'top_productos': top_productos,
                'horas_pico': {
                    'hora_pico': hora_pico,
                    'por_hora': ventas_por_hora,
                },
                'alertas': {
                    'productos_bajo_stock': inv_qs.count(),
                    'tickets_en_espera': espera_qs.count(),
                    'clientes_con_saldo': clientes_qs.count(),
                    'cuentas_por_cobrar_total': str(cartera_total),
                },
            }
        )
