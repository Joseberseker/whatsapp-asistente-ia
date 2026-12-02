import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined

/** Sin VITE_API_URL la app corre en modo demostración (datos ficticios, login libre). */
export const isDemoMode = !import.meta.env.VITE_API_URL

// En modo demo no hay credenciales de Supabase; se usan valores de relleno para que
// createClient no lance, y el cliente nunca se invoca.
export const supabase = createClient(
  supabaseUrl || 'https://demo.supabase.co',
  supabaseAnonKey || 'demo-anon-key',
)
