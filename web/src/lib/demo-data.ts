import { dayKey } from './format'
import type {
  Modo,
  CancelarRespuesta,
  Cliente,
  Conversacion,
  ConversacionDetalle,
  EstadoRecordatorio,
  Me,
  Mensaje,
  Negocio,
  Recordatorio,
  Resumen,
} from './types'

const MIN = 60_000
const HORA = 60 * MIN
const DIA = 24 * HORA

/** ISO de hace `minutos` minutos (negativo = en el futuro). */
const ago = (minutos: number) => new Date(Date.now() - minutos * MIN).toISOString()

export const DEMO_USER = { id: 'demo-user-0001', email: 'demo@asistentes.co' }

const negocios: Negocio[] = [
  {
    id: 1,
    slug: 'asistente-personal',
    nombre: 'Asistente personal',
    tipo: 'personal',
    modulos: ['recordatorios'],
    requiere_registro: false,
    con_numero: true,
    rol: 'admin',
  },
  {
    id: 2,
    slug: 'barberia-el-vestidor',
    nombre: 'Barbería El Vestidor',
    tipo: 'barberia',
    modulos: ['agenda', 'recordatorios', 'registro'],
    requiere_registro: true,
    con_numero: true,
    rol: 'admin',
  },
]

type Turno = ['user' | 'assistant', string, number]

interface ConvSeed {
  wa_id: string
  name: string | null
  /** Se completa con el nombre del cliente registrado cuando existe. */
  turnos: Turno[]
  /** Conversaciones que la IA ya pasó a una persona. */
  modo?: Modo
}

const conversacionesSeed: Record<number, ConvSeed[]> = {
  1: [
    {
      wa_id: '573001112233',
      name: 'Jhon Ador',
      modo: 'humano',
      turnos: [
        ['user', 'Hola', 2],
        ['assistant', '¡Hola, Jhon Ador! ¿En qué puedo ayudarte el día de hoy? 😊', 2],
        ['user', 'Quiero hablar con un asesor', 1],
        ['assistant', 'Entendido, Jhon. He solicitado la asistencia de una persona del equipo para que te atienda. En breve un asesor se pondrá en contacto contigo. 😊', 0],
      ],
    },
    {
      wa_id: '573152345678',
      name: 'Laura Gómez',
      turnos: [
        ['user', 'Hola, buenos días', 190],
        ['assistant', 'Buenos días, Laura. ¿En qué te puedo ayudar hoy?', 189],
        ['user', 'Recuérdame llamar al contador mañana a las 9 am', 12],
        ['assistant', 'Listo, quedó programado: llamar al contador mañana a las 9:00 a. m. Te escribo a esa hora.', 12],
        ['user', 'Y también el viernes a las 4 pm la reunión con el proveedor', 5],
        ['assistant', 'Anotado. El viernes a las 4:00 p. m. te recuerdo la reunión con el proveedor.', 4],
      ],
    },
    {
      wa_id: '573004567890',
      name: 'Andrés',
      turnos: [
        ['user', 'Agrega a la lista de compras: leche, huevos y pan', 95],
        ['assistant', 'Agregué leche, huevos y pan a tu lista de compras. Ahora tienes 6 productos.', 94],
        ['user', 'Qué más tengo en la lista?', 49],
        ['assistant', 'Tu lista actual: leche, huevos, pan, arroz, aceite y café.', 48],
      ],
    },
    {
      wa_id: '573209876543',
      name: 'Mamá',
      turnos: [
        ['user', 'Recuérdame mañana llevar las pastillas a la cita médica', 1250],
        ['assistant', 'Con gusto. Te escribo mañana temprano para que no se te olvide llevar las pastillas.', 1249],
        ['user', 'Gracias mijo', 1248],
      ],
    },
    {
      wa_id: '573187654321',
      name: null,
      turnos: [
        ['user', '¿Qué tengo pendiente esta semana?', 3000],
        ['assistant', 'Esta semana tienes 2 recordatorios pendientes: pagar el arriendo (jueves) y la cita con el odontólogo (sábado, 10:00 a. m.).', 2999],
      ],
    },
    {
      wa_id: '573112223344',
      name: 'Julián Ospina',
      turnos: [
        ['user', 'Hola', 4400],
        ['assistant', 'Hola, Julián. ¿Qué necesitas?', 4399],
        ['user', 'Cancela el recordatorio del gimnasio', 4398],
        ['assistant', 'Hecho, cancelé el recordatorio del gimnasio.', 4397],
      ],
    },
  ],
  2: [
    {
      wa_id: '573143216547',
      name: 'Carlos',
      turnos: [
        ['user', 'Buenas, quiero agendar un corte para este sábado', 40],
        ['assistant', '¡Hola, Carlos! Claro que sí. El sábado tengo disponibles 10:00 a. m., 11:30 a. m. y 3:00 p. m. ¿Cuál te sirve?', 40],
        ['user', 'A las 11:30 con el barbero de siempre', 7],
        ['assistant', 'Perfecto. Quedó tu cita con Mauricio el sábado a las 11:30 a. m. para corte. Te envío un recordatorio ese día.', 7],
        ['user', 'Gracias!', 2],
      ],
    },
    {
      wa_id: '573001239876',
      name: 'Juan',
      turnos: [
        ['user', 'Cuánto cuesta corte + barba?', 120],
        ['assistant', 'El combo corte + barba cuesta $45.000. Si quieres, también puedo agendarte una cita.', 119],
        ['user', 'Dale, mañana a las 5 pm', 26],
        ['assistant', 'Mañana a las 5:00 p. m. está disponible. Agendé tu cita: combo corte + barba, $45.000.', 25],
      ],
    },
    {
      wa_id: '573226547891',
      name: 'Miguel',
      turnos: [
        ['user', 'Hola, quiero una cita', 66],
        ['assistant', 'Hola. Antes de agendar necesito registrarte. ¿Cuál es tu tipo de documento (CC, CE o TI)?', 66],
        ['user', 'CC', 65],
        ['assistant', 'Gracias. Ahora escribe tu número de documento, sin puntos ni espacios.', 65],
      ],
    },
    {
      wa_id: '573158889900',
      name: 'Santiago',
      turnos: [
        ['user', 'Necesito mover mi cita de hoy', 330],
        ['assistant', 'Claro, Santiago. Tienes cita hoy a las 6:00 p. m. ¿Para qué hora la quieres mover?', 330],
        ['user', 'Mejor mañana a la misma hora', 310],
        ['assistant', 'Listo, tu cita quedó para mañana a las 6:00 p. m.', 309],
      ],
    },
    {
      wa_id: '573117654321',
      name: 'Felipe',
      turnos: [
        ['assistant', 'Hola, Felipe. Te recordamos tu cita de mañana a las 9:30 a. m. ¿Nos confirmas?', 1350],
        ['user', 'Confirmado, ahí estaré', 1320],
        ['assistant', 'Gracias por confirmar. ¡Te esperamos!', 1319],
      ],
    },
    {
      wa_id: '573183334455',
      name: 'Esteban',
      turnos: [
        ['user', 'Hola quiero registrarme', 2900],
        ['assistant', 'Con gusto. ¿Cuál es tu nombre completo?', 2899],
        ['user', 'Esteban Vargas Duarte', 2898],
        ['assistant', 'Gracias, Esteban. Por último, ¿cuál es tu correo electrónico?', 2897],
      ],
    },
    {
      wa_id: '573157778899',
      name: 'Laura',
      modo: 'humano',
      turnos: [
        ['user', 'Hola, el corte del sábado me quedó disparejo atrás 😕 quiero hablar con alguien', 1],
        ['assistant', 'Lamento mucho lo del corte, Laura 😔 Te paso con una persona del equipo para que lo revise contigo. 🙋 Te escribirá por aquí en un momento.', 0],
      ],
    },
    {
      wa_id: '573205551212',
      name: 'Daniel',
      turnos: [
        ['user', 'A qué hora abren los domingos?', 1620],
        ['assistant', 'Los domingos atendemos de 9:00 a. m. a 3:00 p. m. ¿Quieres que te agende una cita?', 1619],
      ],
    },
    {
      wa_id: '573012345098',
      name: 'David',
      turnos: [
        ['user', 'Cancelen mi cita del jueves por favor', 4300],
        ['assistant', 'Listo, cancelé tu cita del jueves. Cuando quieras reagendar me escribes.', 4299],
        ['user', 'Gracias', 4298],
      ],
    },
  ],
}

const clientesSeed: Record<number, Cliente[]> = {
  1: [],
  2: [
    {
      wa_id: '573143216547',
      tipo_documento: 'CC',
      numero_documento: '1020304050',
      nombre: 'Carlos Andrés Ramírez Peña',
      email: 'carlos.ramirez@gmail.com',
      paso: 'listo',
      registrado_at: ago(20 * 1440),
      created_at: ago(20 * 1440 + 6),
    },
    {
      wa_id: '573001239876',
      tipo_documento: 'CC',
      numero_documento: '1015987654',
      nombre: 'Juan Sebastián Torres Ruiz',
      email: 'juan.torres@hotmail.com',
      paso: 'listo',
      registrado_at: ago(14 * 1440),
      created_at: ago(14 * 1440 + 4),
    },
    {
      wa_id: '573158889900',
      tipo_documento: 'CC',
      numero_documento: '80123456',
      nombre: 'Santiago Herrera Lozano',
      email: 'santiagoh@gmail.com',
      paso: 'listo',
      registrado_at: ago(9 * 1440),
      created_at: ago(9 * 1440 + 8),
    },
    {
      wa_id: '573117654321',
      tipo_documento: 'CC',
      numero_documento: '1098765432',
      nombre: 'Felipe Quintero Mora',
      email: 'felipe.quintero@outlook.com',
      paso: 'listo',
      registrado_at: ago(6 * 1440),
      created_at: ago(6 * 1440 + 5),
    },
    {
      wa_id: '573012345098',
      tipo_documento: 'CC',
      numero_documento: '1032456781',
      nombre: 'David Felipe Mejía Arango',
      email: 'dfmejia@gmail.com',
      paso: 'listo',
      registrado_at: ago(5 * 1440),
      created_at: ago(5 * 1440 + 3),
    },
    {
      wa_id: '573209998877',
      tipo_documento: 'CE',
      numero_documento: '457812',
      nombre: 'Mauricio Gómez Salazar',
      email: 'mauriciogs@gmail.com',
      paso: 'listo',
      registrado_at: ago(3 * 1440),
      created_at: ago(3 * 1440 + 7),
    },
    {
      wa_id: '573183334455',
      tipo_documento: 'CC',
      numero_documento: '1045678123',
      nombre: 'Esteban Vargas Duarte',
      email: null,
      paso: 'email',
      registrado_at: null,
      created_at: ago(2900),
    },
    {
      wa_id: '573226547891',
      tipo_documento: 'CC',
      numero_documento: null,
      nombre: null,
      email: null,
      paso: 'numero_documento',
      registrado_at: null,
      created_at: ago(66),
    },
  ],
}

function buildRecordatorios(
  items: [string, string, number, EstadoRecordatorio, number][],
): Recordatorio[] {
  // [wa_id, texto, minutos hasta el envío (negativo = pasado), estado, minutos de antelación con que se creó]
  return items.map(([wa_id, text, enMin, status, creadoAntes], i) => ({
    id: i + 1,
    wa_id,
    text,
    due_at: ago(-enMin),
    status,
    sent_at: status === 'sent' ? ago(-enMin - 1) : null,
    created_at: ago(-enMin + creadoAntes),
  }))
}

const recordatorios: Record<number, Recordatorio[]> = {
  1: buildRecordatorios([
    ['573152345678', 'Llamar al contador para revisar la declaración de renta', 1180, 'pending', 12],
    ['573152345678', 'Reunión con el proveedor de empaques a las 4:00 p. m.', 3700, 'pending', 5],
    ['573209876543', 'Llevar las pastillas a la cita médica', 640, 'pending', 1250],
    ['573004567890', 'Comprar leche, huevos y pan', -300, 'sent', 400],
    ['573187654321', 'Pagar el arriendo del apartamento', -2900, 'sent', 6000],
    ['573112223344', 'Ir al gimnasio a las 6:00 a. m.', -4000, 'cancelled', 5000],
    ['573004567890', 'Renovar el SOAT de la moto', -1500, 'failed', 4000],
    ['573187654321', 'Cita con el odontólogo, sábado 10:00 a. m.', 5300, 'pending', 3000],
  ]),
  2: buildRecordatorios([
    ['573143216547', 'Tu cita es el sábado a las 11:30 a. m. con Mauricio. ¡Te esperamos!', 2750, 'pending', 7],
    ['573001239876', 'Mañana a las 5:00 p. m. tienes tu combo corte + barba. ¿Nos confirmas?', 1000, 'pending', 25],
    ['573158889900', 'Recordatorio: tu cita es mañana a las 6:00 p. m.', 1050, 'pending', 309],
    ['573117654321', 'Tu cita es mañana a las 9:30 a. m. ¿Nos confirmas?', -1350, 'sent', 3000],
    ['573012345098', 'Recordatorio: cita del jueves a las 4:00 p. m.', -5800, 'cancelled', 7000],
    ['573143216547', 'Hace un mes de tu último corte. ¿Te agendamos una cita?', -200, 'sent', 43000],
    ['573209998877', 'Tu cita es hoy a las 2:00 p. m. Te esperamos en El Vestidor.', -420, 'sent', 2000],
    ['573001239876', 'Tu cita es hoy a las 8:00 a. m. Te esperamos.', -900, 'sent', 1500],
    ['573158889900', 'Recordatorio: tu cita es hoy a las 6:00 p. m.', -60, 'failed', 700],
    ['573183334455', 'Termina tu registro para poder agendar tu cita.', 480, 'pending', 2800],
    ['573117654321', 'Promoción de la semana: 2x1 en barba los martes.', -3000, 'sent', 9000],
    ['573226547891', 'Termina tu registro para poder agendar tu cita.', 3000, 'pending', 60],
  ]),
}

const mensajesPorDia: Record<number, number[]> = {
  1: [38, 52, 44, 61, 47, 29, 33],
  2: [96, 118, 104, 132, 127, 158, 87],
}

function nombreConversacion(negocioId: number, wa_id: string, name: string | null) {
  const cliente = (clientesSeed[negocioId] ?? []).find((c) => c.wa_id === wa_id)
  return { name, cliente: cliente?.nombre ?? null }
}

interface ConvStore {
  wa_id: string
  name: string | null
  cliente: string | null
  modo: Modo
  mensajes: Mensaje[]
}

function buildConversaciones(): Record<number, ConvStore[]> {
  let nextId = 1
  const store: Record<number, ConvStore[]> = {}
  for (const [id, seeds] of Object.entries(conversacionesSeed)) {
    const negocioId = Number(id)
    store[negocioId] = seeds.map((seed) => {
      const { name, cliente } = nombreConversacion(negocioId, seed.wa_id, seed.name)
      const mensajes = [...seed.turnos]
        .sort((a, b) => b[2] - a[2])
        .map<Mensaje>(([role, content, minutos]) => ({
          id: nextId++,
          role,
          content,
          created_at: ago(minutos),
        }))
      return { wa_id: seed.wa_id, name, cliente, modo: seed.modo ?? 'bot', mensajes }
    })
  }
  return store
}

const conversaciones = buildConversaciones()

/** Solo para grabar demos: simula que el cliente escribe mientras el asesor atiende. */
export function simularMensajeCliente(negocioId: number, wa_id: string, texto: string) {
  const c = conversaciones[negocioId]?.find((x) => x.wa_id === wa_id)
  c?.mensajes.push({ id: Date.now(), role: 'user', content: texto, created_at: new Date().toISOString() })
}

function lastInbound(conv: ConvStore): string | null {
  const inbound = conv.mensajes.filter((m) => m.role === 'user')
  return inbound.length ? inbound[inbound.length - 1].created_at : null
}

function enVentana(conv: ConvStore): boolean {
  const last = lastInbound(conv)
  return !!last && Date.now() - new Date(last).getTime() < DIA
}

function getNegocio(id: number): Negocio {
  const negocio = negocios.find((n) => n.id === id)
  if (!negocio) throw new Error('Negocio no encontrado')
  return negocio
}

function listarConversaciones(negocioId: number): Conversacion[] {
  getNegocio(negocioId)
  return (conversaciones[negocioId] ?? [])
    .map((conv) => ({
      wa_id: conv.wa_id,
      name: conv.name,
      cliente: conv.cliente,
      last_inbound_at: lastInbound(conv),
      ultimo_mensaje: conv.mensajes.at(-1)?.content ?? null,
      en_ventana: enVentana(conv),
      modo: conv.modo,
      _ultimo: conv.mensajes.at(-1)?.created_at ?? '',
    }))
    .sort((a, b) => b._ultimo.localeCompare(a._ultimo))
    .map(({ _ultimo, ...rest }) => rest)
}

function detalleConversacion(negocioId: number, waId: string): ConversacionDetalle {
  const conv = (conversaciones[negocioId] ?? []).find((c) => c.wa_id === waId)
  if (!conv) throw new Error('Conversación no encontrada')
  return { wa_id: conv.wa_id, en_ventana: enVentana(conv), modo: conv.modo, mensajes: conv.mensajes }
}

function resumen(negocioId: number): Resumen {
  const negocio = getNegocio(negocioId)
  const convs = conversaciones[negocioId] ?? []
  const porDia = mensajesPorDia[negocioId] ?? [0, 0, 0, 0, 0, 0, 0]
  const hoy = Date.now()
  const mensajes_por_dia = porDia.map((n, i) => ({
    dia: dayKey(new Date(hoy - (porDia.length - 1 - i) * DIA)),
    n,
  }))
  const recs = recordatorios[negocioId] ?? []
  const count = (s: EstadoRecordatorio) => recs.filter((r) => r.status === s).length
  return {
    negocio,
    mensajes: porDia.reduce((a, b) => a + b, 0) + 214,
    contactos: convs.length + (negocioId === 2 ? 31 : 4),
    contactos_activos_24h: convs.filter(enVentana).length,
    clientes_registrados: (clientesSeed[negocioId] ?? []).filter((c) => c.paso === 'listo').length,
    recordatorios: {
      pending: count('pending'),
      sent: count('sent'),
      failed: count('failed'),
      cancelled: count('cancelled'),
    },
    mensajes_por_dia,
  }
}

function cancelarRecordatorio(negocioId: number, rid: number): CancelarRespuesta {
  const rec = (recordatorios[negocioId] ?? []).find((r) => r.id === rid)
  if (!rec) throw new Error('Recordatorio no encontrado')
  if (rec.status !== 'pending') {
    throw new Error('Solo se pueden cancelar recordatorios pendientes')
  }
  rec.status = 'cancelled'
  return { resultado: `Recordatorio #${rid} cancelado` }
}

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

/** Simula la API del backend con datos ficticios. */
export async function demoFetch<T>(path: string, init?: RequestInit): Promise<T> {
  await delay(250 + Math.random() * 250)
  const method = (init?.method ?? 'GET').toUpperCase()
  const [pathname, query = ''] = path.split('?')
  const params = new URLSearchParams(query)

  if (method === 'GET' && pathname === '/me') {
    const me: Me = { ...DEMO_USER, negocios }
    return me as T
  }

  const m = pathname.match(/^\/negocios\/(\d+)\/(.+)$/)
  if (!m) throw new Error('Ruta no encontrada')
  const negocioId = Number(m[1])
  const rest = m[2]

  if (method === 'GET' && rest === 'resumen') return resumen(negocioId) as T
  if (method === 'GET' && rest === 'conversaciones') return listarConversaciones(negocioId) as T

  const conv = rest.match(/^conversaciones\/([^/]+)$/)
  if (method === 'GET' && conv) {
    return detalleConversacion(negocioId, decodeURIComponent(conv[1])) as T
  }

  if (method === 'GET' && rest === 'recordatorios') {
    getNegocio(negocioId)
    const estado = params.get('estado')
    const lista = (recordatorios[negocioId] ?? [])
      .filter((r) => !estado || r.status === estado)
      .sort((a, b) => b.due_at.localeCompare(a.due_at))
      .map((r) => ({ ...r }))
    return lista as T
  }

  const accion = rest.match(/^conversaciones\/([^/]+)\/(tomar|devolver|mensajes)$/)
  if (method === 'POST' && accion) {
    const c = (conversaciones[negocioId] ?? []).find((x) => x.wa_id === decodeURIComponent(accion[1]))
    if (!c) throw new Error('Conversación no encontrada')
    if (accion[2] !== 'mensajes') {
      c.modo = accion[2] === 'tomar' ? 'humano' : 'bot'
      return { wa_id: c.wa_id, modo: c.modo } as T
    }
    if (c.modo !== 'humano') throw new Error('Toma la conversación antes de responder')
    if (!enVentana(c)) throw new Error('La ventana de 24 h está cerrada: WhatsApp solo permite plantillas')
    const texto = String(JSON.parse(String(init?.body ?? '{}')).texto ?? '')
    const mensaje: Mensaje = { id: Date.now(), role: 'operador', content: texto, created_at: new Date().toISOString() }
    c.mensajes.push(mensaje)
    return mensaje as T
  }

  const cancelar = rest.match(/^recordatorios\/(\d+)\/cancelar$/)
  if (method === 'POST' && cancelar) {
    return cancelarRecordatorio(negocioId, Number(cancelar[1])) as T
  }

  if (method === 'GET' && rest === 'clientes') {
    getNegocio(negocioId)
    return [...(clientesSeed[negocioId] ?? [])].sort((a, b) =>
      b.created_at.localeCompare(a.created_at),
    ) as T
  }

  throw new Error('Ruta no encontrada')
}
