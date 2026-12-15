'use client';

import { useState } from 'react';
import { ExternalLink, Globe, Mail, MessageCircle, Phone, Wrench, X } from 'lucide-react';

const DEV_WEBSITE = 'https://www.rjdevelopment.online/';
const DEV_NAME = 'Ing. Dayron Oswaldo';
const DEV_PHONE_DISPLAY = '56 2456 4960';
const DEV_PHONE_RAW = '525624564960';
const DEV_EMAIL = 'zomberoswaldo67@gmail.com';
const WA_MESSAGE = encodeURIComponent(
  'Hola Ing. Dayron, necesito soporte técnico con el sistema de Punto de Venta (POS).'
);
const WA_URL = `https://wa.me/${DEV_PHONE_RAW}?text=${WA_MESSAGE}`;

export function DeveloperCredit({ variant = 'sidebar' }: { variant?: 'sidebar' | 'login' }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      {variant === 'sidebar' ? (
        <div className="mt-3 flex items-center justify-between border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-500">
          <a
            href={DEV_WEBSITE}
            target="_blank"
            rel="noopener noreferrer"
            className="transition hover:text-slate-300"
          >
            RJ Development
          </a>
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="inline-flex items-center gap-1 text-slate-400 transition hover:text-emerald-400"
            title="Contacto de soporte técnico"
          >
            <Wrench className="h-3 w-3" />
            <span>Soporte</span>
          </button>
        </div>
      ) : (
        <div className="mt-5 text-center text-xs text-slate-400">
          <span>Desarrollado por </span>
          <a
            href={DEV_WEBSITE}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-slate-300 underline-offset-2 hover:text-white hover:underline"
          >
            RJ Development
          </a>
          <span className="mx-1.5 text-slate-600">·</span>
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="font-medium text-slate-300 underline-offset-2 hover:text-emerald-400 hover:underline"
          >
            Soporte Técnico
          </button>
        </div>
      )}

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 text-slate-900 shadow-2xl">
            <div className="mb-4 flex items-start justify-between">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-600">
                  Soporte Técnico y Desarrollo
                </p>
                <h3 className="mt-0.5 text-base font-bold text-slate-900">{DEV_NAME}</h3>
                <p className="text-xs text-slate-500">RJ Development</p>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="Cerrar"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="space-y-2.5 text-xs">
              <a
                href={`tel:+${DEV_PHONE_RAW}`}
                className="flex items-center gap-3 rounded-xl bg-slate-50 px-3.5 py-2.5 text-slate-700 transition hover:bg-slate-100"
              >
                <Phone className="h-4 w-4 shrink-0 text-indigo-600" />
                <div>
                  <p className="text-[10px] uppercase text-slate-400">Teléfono</p>
                  <p className="font-semibold text-slate-800">{DEV_PHONE_DISPLAY}</p>
                </div>
              </a>

              <a
                href={`mailto:${DEV_EMAIL}?subject=Soporte%20Sistema%20POS`}
                className="flex items-center gap-3 rounded-xl bg-slate-50 px-3.5 py-2.5 text-slate-700 transition hover:bg-slate-100"
              >
                <Mail className="h-4 w-4 shrink-0 text-indigo-600" />
                <div className="min-w-0">
                  <p className="text-[10px] uppercase text-slate-400">Correo electrónico</p>
                  <p className="truncate font-semibold text-slate-800">{DEV_EMAIL}</p>
                </div>
              </a>

              <a
                href={DEV_WEBSITE}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-2.5 text-slate-700 transition hover:bg-slate-100"
              >
                <div className="flex items-center gap-3">
                  <Globe className="h-4 w-4 shrink-0 text-indigo-600" />
                  <div>
                    <p className="text-[10px] uppercase text-slate-400">Sitio web</p>
                    <p className="font-semibold text-slate-800">www.rjdevelopment.online</p>
                  </div>
                </div>
                <ExternalLink className="h-3.5 w-3.5 text-slate-400" />
              </a>
            </div>

            <a
              href={WA_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-emerald-700"
            >
              <MessageCircle className="h-4 w-4" />
              Enviar WhatsApp de Soporte
            </a>
          </div>
        </div>
      )}
    </>
  );
}
