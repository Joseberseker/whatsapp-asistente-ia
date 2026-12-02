const TZ = 'America/Bogota'
const LOCALE = 'es-CO'

const partsFormatter = new Intl.DateTimeFormat(LOCALE, {
  timeZone: TZ,
  year: 'numeric',
  month: 'short',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

const dayKeyFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: TZ,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

function getParts(date: Date) {
  const map: Record<string, string> = {}
  for (const p of partsFormatter.formatToParts(date)) map[p.type] = p.value
  return {
    year: map.year,
    day: map.day,
    month: (map.month ?? '').replace('.', ''),
    hour: map.hour,
    minute: map.minute,
  }
}

/** "2 dic, 17:01" (agrega el año si no es el actual) */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  const p = getParts(date)
  const currentYear = getParts(new Date()).year
  const year = p.year !== currentYear ? ` ${p.year}` : ''
  return `${Number(p.day)} ${p.month}${year}, ${p.hour}:${p.minute}`
}

/** "17:01" */
export function formatTime(iso: string): string {
  const p = getParts(new Date(iso))
  return `${p.hour}:${p.minute}`
}

/** Clave de día YYYY-MM-DD en hora de Bogotá */
export function dayKey(date: Date | string): string {
  return dayKeyFormatter.format(typeof date === 'string' ? new Date(date) : date)
}

/** "Hoy", "Ayer" o "2 dic" */
export function formatDayLabel(iso: string): string {
  const key = dayKey(iso)
  const now = new Date()
  if (key === dayKey(now)) return 'Hoy'
  if (key === dayKey(new Date(now.getTime() - 24 * 60 * 60 * 1000))) return 'Ayer'
  const p = getParts(new Date(iso))
  return `${Number(p.day)} ${p.month}`
}

/** "hace 5 min" */
export function formatRelative(iso: string | null | undefined): string {
  if (!iso) return ''
  const diffSec = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  if (diffSec < 45) return 'ahora'
  const min = Math.round(diffSec / 60)
  if (min < 60) return `hace ${min} min`
  const hours = Math.round(min / 60)
  if (hours < 24) return `hace ${hours} h`
  const days = Math.round(hours / 24)
  if (days < 30) return `hace ${days} d`
  const months = Math.round(days / 30)
  if (months < 12) return `hace ${months} ${months === 1 ? 'mes' : 'meses'}`
  const years = Math.round(months / 12)
  return `hace ${years} ${years === 1 ? 'año' : 'años'}`
}

/** Etiquetas del eje del gráfico a partir de "YYYY-MM-DD": "lun 1" */
export function formatChartDay(dia: string): { corto: string; largo: string } {
  const date = new Date(`${dia}T12:00:00-05:00`)
  const weekday = new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, weekday: 'short' })
    .format(date)
    .replace('.', '')
  const day = new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, day: 'numeric' }).format(date)
  const largo = new Intl.DateTimeFormat(LOCALE, {
    timeZone: TZ,
    weekday: 'long',
    day: 'numeric',
    month: 'short',
  })
    .format(date)
    .replace('.', '')
  return { corto: `${weekday} ${day}`, largo }
}

export function formatNumber(n: number): string {
  return new Intl.NumberFormat(LOCALE).format(n)
}

/**
 * 573001234567 -> "+57 300 123 4567".
 * Si el usuario tiene nombre de usuario de WhatsApp, Meta no da el teléfono sino una
 * BSUID (ej. "CO.3130540417327005"): se muestra tal cual, sin "+".
 */
export function formatPhone(waId: string): string {
  if (/^57\d{10}$/.test(waId)) {
    return `+57 ${waId.slice(2, 5)} ${waId.slice(5, 8)} ${waId.slice(8)}`
  }
  return /^\d+$/.test(waId) ? `+${waId}` : `ID ${waId}`
}

export function getInitials(text: string): string {
  const words = text.replace(/[^\p{L}\p{N}\s]/gu, '').trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return '#'
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (words[0][0] + words[1][0]).toUpperCase()
}

const TIPOS_NEGOCIO: Record<string, string> = {
  personal: 'Personal',
  barberia: 'Barbería',
}

export function formatTipoNegocio(tipo: string): string {
  return TIPOS_NEGOCIO[tipo] ?? tipo.charAt(0).toUpperCase() + tipo.slice(1)
}

const PASOS_REGISTRO: Record<string, string> = {
  tipo_documento: 'tipo de documento',
  numero_documento: 'número de documento',
  nombre: 'nombre',
  email: 'correo',
  correo: 'correo',
}

export function formatPaso(paso: string): string {
  return PASOS_REGISTRO[paso] ?? paso.replace(/_/g, ' ')
}
