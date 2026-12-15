from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Caja, MovimientoEfectivo, TurnoCaja


@transaction.atomic
def abrir_turno(
    *,
    sucursal,
    usuario,
    fondo_inicial: Decimal,
    caja: Caja | None = None,
    notas_apertura: str = '',
) -> TurnoCaja:
    if fondo_inicial < Decimal('0.00'):
        raise ValidationError({'fondo_inicial': 'El fondo inicial no puede ser negativo.'})

    if TurnoCaja.objects.filter(
        sucursal=sucursal,
        usuario=usuario,
        estado=TurnoCaja.Estado.ABIERTO,
    ).exists():
        raise ValidationError(
            {'turno': 'Ya tienes un turno abierto en esta sucursal. Ciérralo antes de abrir otro.'}
        )

    if caja is None:
        caja = Caja.objects.filter(sucursal=sucursal, activo=True).order_by('id').first()
        if caja is None:
            raise ValidationError(
                {'caja': 'No existe ninguna caja activa en esta sucursal. Crea una primero.'}
            )
    elif caja.sucursal_id != sucursal.id or not caja.activo:
        raise ValidationError({'caja': 'La caja seleccionada no es válida para esta sucursal.'})

    if TurnoCaja.objects.select_for_update().filter(
        caja=caja,
        estado=TurnoCaja.Estado.ABIERTO,
    ).exists():
        raise ValidationError(
            {'caja': f'La caja {caja.nombre} ya tiene un turno abierto actualmente.'}
        )

    return TurnoCaja.objects.create(
        tenant=sucursal.tenant,
        sucursal=sucursal,
        caja=caja,
        usuario=usuario,
        fondo_inicial=fondo_inicial,
        notas_apertura=(notas_apertura or '').strip(),
    )


@transaction.atomic
def registrar_movimiento_efectivo(
    *,
    turno: TurnoCaja,
    tipo: str,
    monto: Decimal,
    motivo: str,
    usuario,
    autorizado_por=None,
    client_uuid=None,
) -> MovimientoEfectivo:
    if client_uuid is not None:
        existente = MovimientoEfectivo.objects.filter(client_uuid=client_uuid).first()
        if existente:
            return existente

    if turno.estado != TurnoCaja.Estado.ABIERTO:
        raise ValidationError({'turno': 'Solo se pueden registrar movimientos en un turno abierto.'})

    if monto <= Decimal('0.00'):
        raise ValidationError({'monto': 'El monto debe ser mayor a cero.'})

    if not (motivo or '').strip():
        raise ValidationError({'motivo': 'El motivo es obligatorio.'})

    kwargs = {
        'tenant': turno.tenant,
        'sucursal': turno.sucursal,
        'turno': turno,
        'tipo': tipo,
        'monto': monto,
        'motivo': motivo.strip(),
        'usuario': usuario,
        'autorizado_por': autorizado_por,
    }
    if client_uuid is not None:
        kwargs['client_uuid'] = client_uuid

    return MovimientoEfectivo.objects.create(**kwargs)


@transaction.atomic
def cerrar_turno(
    *,
    turno: TurnoCaja,
    usuario_cierre,
    efectivo_contado: Decimal,
    tarjeta_contada: Decimal | None = None,
    transferencia_contada: Decimal | None = None,
    notas_cierre: str = '',
) -> TurnoCaja:
    from ventas.models import PagoVenta, Venta

    turno_locked = TurnoCaja.objects.select_for_update().get(pk=turno.pk)
    if turno_locked.estado != TurnoCaja.Estado.ABIERTO:
        raise ValidationError({'turno': 'Este turno ya fue cerrado previamente.'})

    if efectivo_contado < Decimal('0.00'):
        raise ValidationError({'efectivo_contado': 'El efectivo contado no puede ser negativo.'})

    # Ventas válidas del turno (completadas o con devolución parcial, no en espera ni canceladas)
    estados_contables = [
        Venta.Estado.COMPLETADA,
        Venta.Estado.DEVUELTA_PARCIAL,
        Venta.Estado.DEVUELTA,
    ]
    pagos_qs = PagoVenta.objects.filter(
        venta__turno=turno_locked,
        venta__estado__in=estados_contables,
    )

    def _sum_metodo(metodo):
        return (
            pagos_qs.filter(metodo=metodo).aggregate(total=Sum('monto'))['total']
            or Decimal('0.00')
        )

    ventas_efectivo = _sum_metodo(PagoVenta.Metodo.EFECTIVO)
    ventas_tarjeta = _sum_metodo(PagoVenta.Metodo.TARJETA)
    ventas_transferencia = _sum_metodo(PagoVenta.Metodo.TRANSFERENCIA)
    ventas_credito = _sum_metodo(PagoVenta.Metodo.CREDITO)

    movs_qs = turno_locked.movimientos_efectivo.all()
    entradas = (
        movs_qs.filter(tipo=MovimientoEfectivo.Tipo.ENTRADA).aggregate(total=Sum('monto'))['total']
        or Decimal('0.00')
    )
    salidas = (
        movs_qs.filter(tipo=MovimientoEfectivo.Tipo.SALIDA).aggregate(total=Sum('monto'))['total']
        or Decimal('0.00')
    )

    reembolsos_efectivo = turno_locked.total_reembolsos_efectivo or Decimal('0.00')

    efectivo_esperado = (
        turno_locked.fondo_inicial
        + ventas_efectivo
        + entradas
        - salidas
        - reembolsos_efectivo
    )
    diferencia = efectivo_contado - efectivo_esperado

    turno_locked.total_ventas_efectivo = ventas_efectivo
    turno_locked.total_ventas_tarjeta = ventas_tarjeta
    turno_locked.total_ventas_transferencia = ventas_transferencia
    turno_locked.total_ventas_credito = ventas_credito
    turno_locked.total_entradas_efectivo = entradas
    turno_locked.total_salidas_efectivo = salidas
    turno_locked.efectivo_esperado = efectivo_esperado
    turno_locked.efectivo_contado = efectivo_contado
    turno_locked.diferencia_efectivo = diferencia
    turno_locked.tarjeta_contada = tarjeta_contada
    turno_locked.transferencia_contada = transferencia_contada
    turno_locked.notas_cierre = (notas_cierre or '').strip()
    turno_locked.cerrado_por = usuario_cierre
    turno_locked.fecha_cierre = timezone.now()
    turno_locked.estado = TurnoCaja.Estado.CERRADO
    turno_locked.save()
    return turno_locked
