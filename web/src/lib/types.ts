export type Rol = 'admin' | 'operador'

export interface Negocio {
  id: number
  slug: string
  nombre: string
  tipo: string
  modulos: string[] | null
  requiere_registro: boolean
  con_numero: boolean
  rol: Rol
}

export interface Me {
  id: string
  email: string
  negocios: Negocio[]
}

export interface Resumen {
  negocio: Negocio
  mensajes: number
  contactos: number
  contactos_activos_24h: number
  clientes_registrados: number
  recordatorios: { pending: number; sent: number; failed: number; cancelled: number }
  mensajes_por_dia: { dia: string; n: number }[]
}

export interface Conversacion {
  wa_id: string
  name: string | null
  cliente: string | null
  last_inbound_at: string | null
  ultimo_mensaje: string | null
  en_ventana: boolean
  modo: Modo
}

export interface Mensaje {
  id: number
  role: 'user' | 'assistant' | 'operador'
  content: string
  created_at: string
}

/** bot: responde la IA · humano: un operador tomó la conversación y la IA calla */
export type Modo = 'bot' | 'humano'

export interface ConversacionDetalle {
  wa_id: string
  en_ventana: boolean
  modo: Modo
  mensajes: Mensaje[]
}

export type EstadoRecordatorio = 'pending' | 'sent' | 'failed' | 'cancelled'

export interface Recordatorio {
  id: number
  wa_id: string
  text: string
  due_at: string
  status: EstadoRecordatorio
  sent_at: string | null
  created_at: string
}

export interface CancelarRespuesta {
  resultado: string
}

export interface Cliente {
  wa_id: string
  tipo_documento: string | null
  numero_documento: string | null
  nombre: string | null
  email: string | null
  paso: string
  registrado_at: string | null
  created_at: string
}
