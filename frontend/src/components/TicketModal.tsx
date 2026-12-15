'use client';

import { useEffect, useState } from 'react';
import { Copy, FileText, Printer, X } from 'lucide-react';
import { abrirTicketPdf, apiRequest } from '@/lib/api';
import type { TicketPayload } from '@/lib/types';

export function TicketModal({
  ventaId,
  onClose,
}: {
  ventaId: number;
  onClose: () => void;
}) {
  const [ancho, setAncho] = useState<58 | 80>(80);
  const [ticket, setTicket] = useState<TicketPayload | null>(null);
  const [cargando, setCargando] = useState(true);
  const [copiado, setCopiado] = useState(false);

  useEffect(() => {
    setCargando(true);
    apiRequest<TicketPayload>(`/ventas/${ventaId}/ticket/?ancho=${ancho}`)
      .then(setTicket)
      .finally(() => setCargando(false));
  }, [ventaId, ancho]);

  const copiarEscPos = async () => {
    if (!ticket) return;
    await navigator.clipboard.writeText(ticket.escpos_base64);
    setCopiado(true);
    setTimeout(() => setCopiado(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="flex max-h-[90vh] w-full max-w-lg flex-col rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Printer className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-bold text-slate-900">
              Ticket {ticket?.datos.venta.folio ?? `#${ventaId}`}
            </h2>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-5 py-2.5">
          <div className="flex items-center gap-2 text-xs">
            <span className="font-medium text-slate-600">Ancho térmico:</span>
            {([80, 58] as const).map((mm) => (
              <button
                key={mm}
                onClick={() => setAncho(mm)}
                className={`rounded-lg px-2.5 py-1 font-semibold transition ${
                  ancho === mm
                    ? 'bg-indigo-600 text-white'
                    : 'bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100'
                }`}
              >
                {mm}mm
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={copiarEscPos}
              disabled={!ticket}
              className="flex items-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            >
              <Copy className="h-3.5 w-3.5" />
              {copiado ? 'ESC/POS copiado' : 'Copiar ESC/POS'}
            </button>
            <button
              onClick={() => abrirTicketPdf(ventaId, ancho)}
              className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <FileText className="h-3.5 w-3.5" />
              Abrir PDF ({ancho}mm)
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto bg-slate-100 p-5">
          {cargando ? (
            <p className="py-8 text-center text-sm text-slate-500">Generando vista previa...</p>
          ) : (
            <pre className="mx-auto w-fit rounded-xl border border-slate-200 bg-white p-4 font-mono text-xs leading-relaxed text-slate-800 shadow-sm">
              {ticket?.texto_plano}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
