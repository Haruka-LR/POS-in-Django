from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from rest_framework.exceptions import ValidationError

from caja.models import MovimientoEfectivo, TurnoCaja
from caja.services import registrar_movimiento_efectivo
from .models import AbonoCliente, Cliente


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def generar_folio_abono(sucursal) -> str:
    ultimo = (
        AbonoCliente.objects.select_for_update()
        .filter(sucursal=sucursal)
        .order_by('-id')
        .first()
    )
    siguiente = 1
    if ultimo and ultimo.folio.startswith('ABO-'):
        try:
            siguiente = int(ultimo.folio.split('-')[-1]) + 1
        except ValueError:
            siguiente = AbonoCliente.objects.filter(sucursal=sucursal).count() + 1
    return f'ABO-{siguiente:06d}'


@transaction.atomic
def registrar_abono_cliente(
    *,
    sucursal,
    cliente: Cliente,
    usuario,
    metodo: str,
    monto: Decimal,
    referencia: str = '',
    notas: str = '',
    client_uuid=None,
) -> tuple[AbonoCliente, bool]:
    """
    Registra un abono a cuenta por cobrar de un cliente:
    - Idempotente por client_uuid.
    - Descuenta atómicamente saldo_pendiente.
    - Si el abono es en efectivo, registra entrada de efectivo en el turno abierto.
    """
    if client_uuid is not None:
        existente = AbonoCliente.objects.filter(client_uuid=client_uuid).first()
        if existente:
            return existente, False

    monto = _q2(monto)
    if monto <= Decimal('0.00'):
        raise ValidationError({'monto': 'El monto del abono debe ser mayor a cero.'})

    if cliente.tenant_id != sucursal.tenant_id:
        raise ValidationError({'cliente': 'El cliente no pertenece a tu negocio.'})

    cliente_locked = Cliente.objects.select_for_update().get(pk=cliente.pk)
    if cliente_locked.saldo_pendiente <= Decimal('0.00'):
        raise ValidationError({'cliente': 'Este cliente no tiene saldo pendiente por cobrar.'})

    if monto > cliente_locked.saldo_pendiente:
        raise ValidationError(
            {
                'monto': (
                    f'El abono (${monto}) excede el saldo pendiente actual '
                    f'(${cliente_locked.saldo_pendiente}).'
                )
            }
        )

    turno = TurnoCaja.objects.filter(
        sucursal=sucursal,
        usuario=usuario,
        estado=TurnoCaja.Estado.ABIERTO,
    ).first()

    if metodo == AbonoCliente.Metodo.EFECTIVO and not turno:
        raise ValidationError(
            {'turno': 'Debes tener un turno de caja abierto para recibir abonos en efectivo.'}
        )

    folio = generar_folio_abono(sucursal)
    saldo_anterior = cliente_locked.saldo_pendiente
    saldo_nuevo = _q2(saldo_anterior - monto)

    cliente_locked.saldo_pendiente = saldo_nuevo
    cliente_locked.save(update_fields=['saldo_pendiente', 'actualizado_en'])

    kwargs = {
        'tenant': sucursal.tenant,
        'sucursal': sucursal,
        'folio': folio,
        'cliente': cliente_locked,
        'turno': turno,
        'usuario': usuario,
        'metodo': metodo,
        'monto': monto,
        'saldo_anterior': saldo_anterior,
        'saldo_nuevo': saldo_nuevo,
        'referencia': (referencia or '').strip(),
        'notas': (notas or '').strip(),
    }
    if client_uuid is not None:
        kwargs['client_uuid'] = client_uuid

    abono = AbonoCliente.objects.create(**kwargs)

    if metodo == AbonoCliente.Metodo.EFECTIVO and turno:
        registrar_movimiento_efectivo(
            turno=turno,
            tipo=MovimientoEfectivo.Tipo.ENTRADA,
            monto=monto,
            motivo=f'Abono {folio} de cliente {cliente_locked.nombre}',
            usuario=usuario,
        )

    return abono, True
