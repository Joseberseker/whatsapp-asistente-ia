# Diseño: plataforma multinegocio de asistentes de WhatsApp

Fecha: 2026-11-26 · Revisado: 2026-12-02 (Supabase, ambientes, Wompi) · Estado: **aprobado**

## Intención
Convertir el asistente de un solo uso en una **plataforma**: un backend que atiende a **varios negocios simulados** (tenants), cada uno con su personalidad, sus herramientas y, más adelante, su RAG y sus Flows. Todo se opera desde **un dashboard** con login y módulos.

Primeros negocios:
- **personal**: el número actual. Asistente general de Jose: recordatorios (también recurrentes), notas y tareas; más adelante, ofertas y correo.
- **barbería "El Vestidor"**: citas, servicios, FAQ, traspaso a humano y leads. Su web y su admin corren en local.
- **tienda**: catálogo, pedidos y cobro con **Wompi sandbox** (pagos simulados).

Después: boletería, cupo de préstamo, operaciones bancarias, etc. Todo simulado.

## Objetivos / no-objetivos
- ✅ Negocio = fila en `tenants`. El número se asocia en la base y se puede reasignar.
- ✅ Datos aislados por negocio (`tenant_id` en cada tabla).
- ✅ Dos ambientes: **local** (desarrollo) y **prod**. CI/CD con GitHub Actions.
- ✅ Dashboard React con login, panel lateral, selector de negocio y módulos.
- ✅ Traspaso a un humano con chat en vivo.
- ✅ Commits atómicos, un PR por funcionalidad y capturas en cada PR con UI.
- ❌ Por ahora: SOLID estricto, endurecimiento de seguridad y optimización.
- ❌ Anti-objetivo: cobrar o recibir reservas de personas reales. Wompi solo en sandbox; la web de la barbería no se publica.

## Decisiones
1. **Datos en Supabase (Postgres)**; la lógica sigue en nuestro backend FastAPI (Python). Supabase no aloja procesos Python persistentes, así que el servidor corre en local y en prod en la VM de Oracle (PR #9).
2. **El negocio se identifica por `phone_number_id`**, que Meta envía en `metadata` de cada webhook. Hay una sola URL `/webhook` para todas las apps de Meta. Cada número de prueba (uno por app de Meta) se enlaza a un tenant en la base, y reasignarlo es un `UPDATE`, por ejemplo un número "demo" que hoy apunta a la barbería y mañana a la tienda.
3. **Dashboard en React** (Vite + shadcn/ui), diseñado con ayuda de v0. FastAPI expone una API JSON.
4. **Login con Supabase Auth**: el backend valida el JWT y `memberships` define a qué negocios accede cada usuario.
5. **Seguridad de la base**: RLS activado sin políticas en las tablas del backend. La API pública de Supabase (anon/authenticated) no ve nada; solo el backend, con la conexión directa, lee y escribe.

## Ambientes
| | Local (desarrollo y pruebas) | Prod |
|---|---|---|
| Base | `supabase start` (Docker) | Proyecto Supabase en la nube (plan gratis) |
| Servidor | `uvicorn` + ngrok | VM Oracle Always Free + Caddy (PR #9) |
| Migraciones | `supabase db reset` | `supabase db push` desde Actions |

**CI/CD (GitHub Actions)**
- **En cada PR:** pytest contra un Postgres de servicio, con las migraciones aplicadas.
- **En cada push a `main`:** `supabase db push` a prod, luego un deploy por SSH a la VM (`git pull` + `docker compose up -d --build`).
- Staging persistente: no por ahora (las ramas de Supabase son de pago). Local cumple ese rol.

Límites del plan gratis: 2 proyectos por organización y pausa tras 7 días de poca actividad. Hay que liberar un proyecto existente para prod.

## Arquitectura
```
WhatsApp (n° personal) ─┐
WhatsApp (n° demo)     ─┼─► POST /webhook ─► tenant por phone_number_id ─► firma con el app_secret de ESE tenant
Wompi (sandbox)        ─┴─► POST /webhook/wompi (fase I)        │
                                                                ▼
                              núcleo: store · agent · módulos (filtrado por tenant) ─► Supabase Postgres
                                                                ▲
Dashboard React (Supabase Auth) ─── /api/* (JWT) ───────────────┤
Web barbería (local)            ─── /api/public/barberia/* ─────┘
```

### Tenant
Tabla `tenants`: `slug`, `nombre`, `tipo`, credenciales de WhatsApp (`phone_number_id`, `wa_token`, `app_secret`, `plantilla`), `system_prompt`, `modulos` (herramientas habilitadas) y `faq`.
- El tenant `personal` se crea y actualiza en cada arranque a partir del `.env`, así no se rompe lo que ya funciona.
- El agente arma el prompt y las herramientas **según el tenant**.

### Traspaso a un humano
- Cada conversación tiene un `modo`: `bot` o `humano`.
- Pasa a `humano` con la tool `solicitar_humano` o con el botón **Tomar conversación**.
- En modo `humano` la IA calla y el operador responde desde el dashboard. Solo es posible dentro de la ventana de 24 h.
- **Devolver al bot** vuelve a `bot`.
- Tiempo real: por ahora el dashboard consulta cada 5 s (polling). Supabase Realtime queda para cuando corra Supabase (local o nube): exige políticas RLS de lectura para `authenticated` sobre `messages`.

### Módulos del dashboard
Resumen · Conversaciones · Recordatorios · Barbería (Reservas, Servicios, Barberos) · Leads · Tienda (Pedidos) · Configuración. El menú muestra solo lo habilitado para el negocio elegido.

### Barbería
Tablas `sedes`, `barberos`, `servicios` y `reservas`, con la semilla de `el-vestidor-barberia/supabase/schema.sql`.
- Disponibilidad: horario de la sede, menos las reservas.
- Tools: `consultar_servicios`, `info_negocio`, `consultar_disponibilidad`, `agendar_cita`, `mis_citas`, `reprogramar_cita`, `cancelar_cita`, `registrar_lead` y `solicitar_humano`.
- Recordatorios automáticos 24 h y 1 h antes de la cita.
- La web consume nuestra API y se rediseña con v0. Su admin usa Supabase Auth. Solo corre en local.

### Tienda + Wompi (sandbox)
- Tools: `ver_catalogo`, `agregar_al_carrito`, `ver_carrito` y `pagar`.
- `pagar` crea un link de pago de Wompi sandbox.
- El webhook de eventos de Wompi (con la firma verificada) marca el pedido como pagado, y el bot le avisa al cliente.

### Registro de clientes (antes de hablar con el bot)
Hoy no se pueden publicar WhatsApp Flows sin verificar el negocio, así que el registro es **conversacional**. Es una máquina de estados en código, no la IA, para que sea determinista. El paso a Flows queda para cuando el negocio esté verificado.
- Tabla `clientes`: `tenant_id`, `wa_id` (teléfono o BSUID), `tipo_documento` (CC, CE, TI, PA, PPT, NIT), `numero_documento`, `nombre`, `email`, `acepto_datos_at` y `registrado_at`. El documento es único por negocio.
- Pasos:
  1. Autorización de tratamiento de datos (Ley 1581 de 2012, habeas data). Sin aceptación no se continúa.
  2. Tipo de documento, con lista numerada.
  3. Número de documento.
  4. Nombre.
  5. Correo.
  6. Confirmación.
- Cada paso valida (formato de documento y correo) y repite la pregunta si el dato no es válido. El estado vive en la base, así que sobrevive a reinicios.
- Se activa por negocio con `tenants.requiere_registro`. El bot solo responde con IA a contactos registrados, y la IA recibe el nombre del cliente.
- Más adelante la IA podrá usar esos datos en sus tools, por ejemplo "mis citas" por documento.

### Oleada 1 (negocio personal)
`recordatorio_recurrente` (diario, semanal, días específicos) + `notas` y `tareas`.

## Fases (un PR o más por fase)
| Fase | Contenido |
|---|---|
| A | Supabase local + migraciones · tenants · `tenant_id` · SQLite → Postgres · tenant por `phone_number_id` · CI de tests |
| A2 | Registro conversacional de clientes (tipo y número de documento, nombre, correo, autorización de datos) |
| B | API JSON + Supabase Auth + memberships |
| C | Dashboard React: login, layout, Resumen, Recordatorios, Conversaciones (reemplaza HTMX) |
| D | Traspaso a humano (backend + chat con Realtime) |
| E | Barbería: modelo, semilla, disponibilidad, tools y recordatorios de cita |
| F | Módulos de barbería en el dashboard |
| G | Web de la barbería sobre nuestra API + rediseño con v0 + admin (repo barbería) |
| H | Oleada 1: recurrentes, notas y tareas |
| I | Tienda + Wompi sandbox |
| J | Prod: proyecto Supabase en la nube + VM + deploy con Actions |

## Riesgos
- Cuota de Gemini compartida entre negocios: alcanza para demos.
- El número de prueba permite 5 destinatarios por app.
- Las credenciales de cada tenant se guardan en la base, protegidas por RLS; cifrarlas queda para la fase de seguridad.
- Pausa de Supabase gratis por inactividad: prod puede requerir reactivarlo a mano.
