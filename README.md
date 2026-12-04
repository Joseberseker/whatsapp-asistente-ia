# WhatsApp Asistente IA

Asistente de WhatsApp con IA sobre la **WhatsApp Cloud API oficial de Meta**, **multinegocio**: cada negocio (tenant) tiene su número, su personalidad y sus módulos. Es un **núcleo genérico** (webhook seguro, memoria, agente con function calling) al que se le **enchufan módulos de negocio**, más un **dashboard** para operarlo. Corre con costo $0 usando el número de prueba de Meta, la capa gratuita de Gemini y un túnel de ngrok.

> Funcionalidades actuales: **registro de clientes** con botones y listas interactivas, y **recordatorios** en lenguaje natural ("recuérdame pagar la luz mañana a las 9") que llegan a la hora exacta.

### Demo: registro + recordatorio (número real, datos ficticios)
🎥 [Ver el video de la demo](https://youtube.com/shorts/MnlCXd3MUSQ)

<table>
  <tr>
    <td><img src="docs/img/demo-registro-1.webp" alt="Bienvenida y autorización de tratamiento de datos con botones Sí, acepto / No acepto"></td>
    <td><img src="docs/img/demo-registro-2.webp" alt="Tipo de documento elegido de una lista, número y nombre"></td>
    <td><img src="docs/img/demo-registro-3.webp" alt="Correo y confirmación de datos con botones"></td>
    <td><img src="docs/img/demo-registro-4.webp" alt="Registro completo, el usuario pide un recordatorio en 1 minuto y le llega a la hora"></td>
  </tr>
  <tr>
    <td><sub>1. Autorización de datos (Ley 1581) con <b>botones</b></sub></td>
    <td><sub>2. Tipo de documento en una <b>lista</b>; número y nombre validados</sub></td>
    <td><sub>3. Correo y <b>confirmación</b> de los datos</sub></td>
    <td><sub>4. Ya registrado: "recuérdame en 1 minuto…" y llega puntual</sub></td>
  </tr>
</table>

### Demo: agenda de citas para una barbería (número de prueba)
🎥 [Ver el video de la demo](https://youtube.com/shorts/dWz-LcqPYKk)

Cada negocio es un tenant: el número de prueba de Meta atiende a la barbería *El Vestidor* y el número real al asistente personal, con el mismo backend.
<table>
  <tr>
    <td><img src="docs/img/demo-barberia-1.jpg" alt="La IA pregunta la sede con botones"></td>
    <td><img src="docs/img/demo-barberia-2.png" alt="Lista de horas libres con el barbero"></td>
    <td><img src="docs/img/demo-barberia-3.webp" alt="Cita confirmada con resumen"></td>
    <td><img src="docs/img/demo-barberia-4.webp" alt="El cliente consulta sus citas"></td>
  </tr>
  <tr>
    <td><sub>1. Sede con <b>botones</b></sub></td>
    <td><sub>2. Horas <b>libres de verdad</b> por barbero en una <b>lista</b> (calculadas en código, no por la IA)</sub></td>
    <td><sub>3. Cita confirmada con resumen; recordatorios 24 h y 1 h antes</sub></td>
    <td><sub>4. "¿Qué citas tengo?" con botones para gestionarlas</sub></td>
  </tr>
</table>

### Demo: traspaso a un asesor humano
🎥 Videos de la demo: [en WhatsApp](https://youtube.com/shorts/hGasUR9B_LQ) · [en el panel del asesor](https://youtu.be/3B5ESAFRhuQ)

<table>
  <tr>
    <td width="26%"><img src="docs/img/demo-traspaso-1.webp" alt="El cliente pide un asesor, la IA hace el traspaso y responde el operador"></td>
    <td width="26%"><img src="docs/img/demo-traspaso-2.webp" alt="La conversación sigue con el operador; la IA no interviene"></td>
    <td><img src="docs/img/dashboard/07-traspaso-humano.png" alt="Chat del dashboard en modo Humano: el operador responde desde la caja de texto"></td>
  </tr>
  <tr>
    <td><sub>1. "Quiero hablar con un asesor": la IA usa la tool <code>solicitar_humano</code> y avisa</sub></td>
    <td><sub>2. Responde una persona; la IA calla mientras tanto</sub></td>
    <td><sub>3. El operador escribe desde el dashboard y puede <b>devolver al bot</b></sub></td>
  </tr>
</table>

### Operación

<table>
  <tr>
    <td width="30%" valign="top"><img src="docs/img/demo-whatsapp.jpeg" alt="Conversación real en WhatsApp: el usuario pide un recordatorio en lenguaje natural y el bot lo envía a la hora exacta"></td>
    <td valign="top"><img src="docs/img/dashboard.png" alt="Dashboard del asistente: métricas, conversaciones, mensajes por día y estado de los recordatorios"></td>
  </tr>
  <tr>
    <td><sub><b>Uso real en WhatsApp</b>: "recuérdame en 10 minutos…" → el recordatorio llega a las 18:52 en punto.</sub></td>
    <td><sub><b>Dashboard de operación</b> (datos de demostración), se actualiza solo cada 5 s con HTMX.</sub></td>
  </tr>
</table>

## Arquitectura

```
 WhatsApp ──► Meta Cloud API ──► POST /webhook ─┐  negocio por phone_number_id → firma HMAC con
 (1 app de Meta por negocio)                    │  su App Secret + dedupe, 200 inmediato
                                                ▼
                                   store (Supabase Postgres: tenants, contactos, mensajes, ventana 24 h)
                                                ▼
                                   agent (Gemini + personalidad y módulos del negocio)
                                                ▼
                                   modules/ ── reminders ── (citas, FAQ RAG, tienda… →)
                                                │
          ◄── send_text / send_template ◄───────┘   loop asyncio: envía recordatorios vencidos
                                                    (texto libre en ventana, plantilla fuera)
 Navegador ──► /dashboard (FastAPI + Jinja + HTMX, HTTP Basic)
```

| Archivo | Rol |
|---|---|
| `src/whatsapp.py` | Firma del webhook, parseo del payload, envío de texto y plantillas |
| `src/tenants.py` | Negocios: cuál recibe cada número y la sincronización del negocio `personal` desde el `.env` |
| `src/store.py` | Postgres: contactos, historial, deduplicación y regla de las 24 h, todo por negocio |
| `supabase/migrations/` | Esquema versionado; el mismo se aplica en local, en CI y en prod |
| `src/agent.py` | Gemini con historial y bucle de function calling sobre las tools de los módulos |
| `src/modules/` | Módulos de negocio (`TOOLS` + `HANDLERS`) |
| `src/dashboard/` | Panel de operación en tiempo real |

## Decisiones de diseño
- **Ventana de 24 h de WhatsApp**: el núcleo sabe si puede enviar texto libre o si tiene que usar una plantilla aprobada. Es la regla que más proyectos de WhatsApp pasan por alto.
- **Webhook robusto**: valida `X-Hub-Signature-256`, responde 200 de inmediato (Meta reintenta si tardas) y deduplica por `message.id`.
- **Function calling manual**: los errores de una tool vuelven al modelo como texto, así el usuario recibe una explicación y no un silencio. Máximo 4 rondas.
- **Multinegocio por datos, no por código**: el negocio se resuelve por el `phone_number_id` que manda Meta, así que reasignar un número de prueba a otro negocio es un `UPDATE`. Los datos llevan `tenant_id` y la IA solo ve las tools habilitadas para ese negocio.
- **Supabase con RLS cerrado**: las tablas tienen RLS sin políticas; la API pública de Supabase no ve nada, solo el backend por conexión directa.
- **Sin infraestructura extra**: el programador de envíos es un loop asyncio sobre Postgres; no hace falta Celery, Redis ni APScheduler para esta escala.
- **Dashboard cerrado por defecto**: queda expuesto por el mismo túnel que el webhook, así que sin `DASHBOARD_PASSWORD` no se abre.

## Cómo correrlo
1. Configura Meta, ngrok y Gemini siguiendo [`docs/setup-meta.md`](docs/setup-meta.md) y copia `.env.example` a `.env`.
2. Levanta la base local con la [CLI de Supabase](https://supabase.com/docs/guides/local-development) (requiere Docker):
   ```bash
   supabase start      # Postgres en 127.0.0.1:54322 con las migraciones aplicadas
   ```
   Al arrancar, la app crea el negocio `personal` con las credenciales del `.env`.
3. Levanta la app:
   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   .venv/bin/uvicorn src.app:app --port 8000
   ```
   o con `docker compose up -d --build`.
4. Expón el webhook con `ngrok http --url=<tu-dominio> 8000`.
5. Escríbele al número de prueba y abre `http://localhost:8000/dashboard`.

Tests: `.venv/bin/pytest` con `supabase start` corriendo (crean y usan una base `asistente_test` desechable; Gemini y la Graph API van simulados). En GitHub Actions corren contra un servicio Postgres en cada PR.

## Dashboard (React)
`web/`: Vite + React + TypeScript + Tailwind + shadcn/ui, diseñado con v0. Login con Supabase Auth, panel lateral con selector de negocio y módulos **Resumen**, **Conversaciones** (bandeja + chat, ventana de 24 h), **Recordatorios** (filtros y cancelar) y **Clientes** (registro). Modo claro/oscuro.

<table>
  <tr>
    <td><img src="docs/img/dashboard/01-login.png" alt="Login minimalista"></td>
    <td><img src="docs/img/dashboard/02-resumen.png" alt="Resumen con KPIs y mensajes por día"></td>
  </tr>
  <tr>
    <td><img src="docs/img/dashboard/04-chat.png" alt="Bandeja de conversaciones y chat"></td>
    <td><img src="docs/img/dashboard/05-recordatorios.png" alt="Recordatorios con filtro por estado"></td>
  </tr>
</table>

```bash
cd web && cp .env.example .env.local   # sin VITE_API_URL corre en modo demo con datos ficticios
npm install && npm run dev             # http://localhost:5173
```

## API del dashboard
JSON bajo `/api`, con login de **Supabase Auth**. El front manda `Authorization: Bearer <access_token>` y el backend valida el JWT: con las llaves públicas del proyecto (JWKS, RS256/ES256) en la nube, o con `SUPABASE_JWT_SECRET` (HS256) en local. Cada usuario solo ve los negocios donde es miembro (`memberships`). Si no lo es, recibe 404, para no revelar qué negocios existen.

| Endpoint | Qué devuelve |
|---|---|
| `GET /api/me` | Usuario y sus negocios (sin credenciales de WhatsApp) |
| `GET /api/negocios/{id}/resumen` | Mensajes, contactos, clientes registrados, recordatorios por estado, mensajes por día |
| `GET /api/negocios/{id}/conversaciones` | Bandeja: último mensaje, cliente registrado y si la ventana de 24 h está abierta |
| `GET /api/negocios/{id}/conversaciones/{wa_id}` | Últimos 100 mensajes y el modo (`bot` o `humano`) |
| `POST …/conversaciones/{wa_id}/tomar` · `POST …/devolver` | Traspaso a humano: el operador toma la conversación (la IA calla) o se la devuelve al bot |
| `POST …/conversaciones/{wa_id}/mensajes` `{texto}` | El operador responde por WhatsApp. Solo en modo humano y con la ventana de 24 h abierta (409 si no) |
| `GET /api/negocios/{id}/recordatorios?estado=` · `POST …/{rid}/cancelar` | Recordatorios |
| `GET /api/negocios/{id}/clientes` | Clientes y su paso en el registro |

Dar acceso a un usuario ya creado en Supabase Auth: `python -m src.cli acceso correo@dominio.com personal [--rol operador]`.

## Cómo agregar un módulo
```python
# src/modules/mi_modulo.py
def consultar_stock(tenant: dict, wa_id: str, producto: str) -> str:
    return f"Quedan 3 unidades de {producto}."

TOOLS = [{"name": "consultar_stock", "description": "Stock disponible de un producto.",
          "parameters": {"type": "object", "properties": {"producto": {"type": "string"}}, "required": ["producto"]}}]
HANDLERS = {"consultar_stock": consultar_stock}
```
Después lo sumas en `src/modules/__init__.py` → `MODULES = {"reminders": reminders, "mi_modulo": mi_modulo}`. El agente se lo ofrece a la IA en los negocios cuyo `tenants.modulos` lo incluya (o en todos si es `NULL`).

## Limitaciones conocidas
- El número de prueba solo envía a **5 números verificados**. Para producción hace falta un número propio y la verificación del negocio en Meta.
- Fuera de la ventana de 24 h, los recordatorios dependen de que la plantilla `recordatorio` esté aprobada.
- Solo entiende texto (por ahora no procesa audios, imágenes ni ubicaciones).
- Un solo proceso y una conexión a la base por operación: pensado para demo o pyme, no para alta concurrencia.
- Las credenciales de cada negocio se guardan en la tabla `tenants` (protegida por RLS) sin cifrar.

## Roadmap de módulos
- [x] Recordatorios
- [x] **Citas**: agendar, consultar y cancelar contra Supabase, con recordatorio automático para reducir inasistencias
- [ ] **FAQ con RAG**: reutilizar el núcleo de [rag-faq-telegram](https://github.com/Joseberseker/rag-faq-telegram)
- [x] **Traspaso a humano**: la IA lo pide con la tool `solicitar_humano` o el operador toma la conversación desde el dashboard; mientras tanto la IA calla
- [ ] **Tienda/pedidos**: catálogo, pedido, estado y dashboard de ventas
- [ ] **Campañas y encuestas NPS** con plantillas

## Stack
Python 3.12 · FastAPI · WhatsApp Cloud API · Google Gemini (`google-genai`) · Supabase (Postgres) · Jinja2 + HTMX · Docker · pytest

Licencia MIT.
