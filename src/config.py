import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Credenciales del negocio "personal": se copian a la tabla tenants al arrancar.
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET", "")
# Número de prueba de Meta (misma app): negocio "demo", reasignable en la base. Vacío = sin demo.
WHATSAPP_DEMO_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_DEMO_PHONE_NUMBER_ID", "")
WHATSAPP_VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")  # uno solo para todas las apps de Meta
WHATSAPP_REMINDER_TEMPLATE = os.environ.get("WHATSAPP_REMINDER_TEMPLATE", "recordatorio")
WHATSAPP_TEMPLATE_LANG = os.environ.get("WHATSAPP_TEMPLATE_LANG", "es")
GRAPH_API_URL = os.environ.get("GRAPH_API_URL", "https://graph.facebook.com/v23.0")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
GEMINI_FALLBACK_MODELS = os.environ.get("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash-lite,gemma-4-26b-a4b-it")  # en orden; vacío = sin respaldo

TZ = ZoneInfo(os.environ.get("TZ", "America/Santiago"))
# Postgres de Supabase. Por defecto, el local de `supabase start`.
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

# --- Supabase Auth (login del dashboard) ---
SUPABASE_URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321").rstrip("/")
# Si está, los JWT se validan con este secreto (HS256, el default de `supabase start`);
# si no, con las llaves públicas del proyecto (JWKS, RS256/ES256), lo recomendado en la nube.
SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

DASHBOARD_USER = os.environ.get("DASHBOARD_USER", "admin")
DASHBOARD_PASSWORD = os.environ.get("DASHBOARD_PASSWORD", "")
