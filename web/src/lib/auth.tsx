import type { Session } from '@supabase/supabase-js'
import { useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { Spinner } from '@/components/ui/spinner'
import { DEMO_USER } from './demo-data'
import { isDemoMode, supabase } from './supabase'

interface AuthUser {
  id: string
  email: string
}

interface AuthContextValue {
  user: AuthUser | null
  session: Session | null
  loading: boolean
  signIn: (email: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const DEMO_KEY = 'demo-session-email'

function traducirError(message: string): string {
  const m = message.toLowerCase()
  if (m.includes('invalid login credentials')) return 'Correo o contraseña incorrectos.'
  if (m.includes('email not confirmed')) return 'Debes confirmar tu correo antes de ingresar.'
  if (m.includes('rate limit') || m.includes('too many')) {
    return 'Demasiados intentos. Espera un momento e inténtalo de nuevo.'
  }
  if (m.includes('fetch') || m.includes('network')) {
    return 'No se pudo conectar con el servidor. Revisa tu conexión.'
  }
  return 'No fue posible iniciar sesión. Inténtalo de nuevo.'
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [session, setSession] = useState<Session | null>(null)
  const [demoEmail, setDemoEmail] = useState<string | null>(() =>
    isDemoMode ? localStorage.getItem(DEMO_KEY) : null,
  )
  const [loading, setLoading] = useState(!isDemoMode)

  useEffect(() => {
    if (isDemoMode) return
    const { data } = supabase.auth.onAuthStateChange((_event, next) => {
      setSession(next)
      setLoading(false)
    })
    return () => data.subscription.unsubscribe()
  }, [])

  const signIn = useCallback(async (email: string, password: string) => {
    if (isDemoMode) {
      await new Promise((resolve) => setTimeout(resolve, 600))
      localStorage.setItem(DEMO_KEY, email.trim() || DEMO_USER.email)
      setDemoEmail(email.trim() || DEMO_USER.email)
      return
    }
    const { error } = await supabase.auth.signInWithPassword({ email, password })
    if (error) throw new Error(traducirError(error.message))
  }, [])

  const signOut = useCallback(async () => {
    if (isDemoMode) {
      localStorage.removeItem(DEMO_KEY)
      setDemoEmail(null)
    } else {
      await supabase.auth.signOut()
    }
    queryClient.clear()
  }, [queryClient])

  const value = useMemo<AuthContextValue>(() => {
    const user: AuthUser | null = isDemoMode
      ? demoEmail
        ? { id: DEMO_USER.id, email: demoEmail }
        : null
      : session?.user
        ? { id: session.user.id, email: session.user.email ?? '' }
        : null
    return { user, session, loading, signIn, signOut }
  }, [demoEmail, session, loading, signIn, signOut])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth debe usarse dentro de AuthProvider')
  return ctx
}

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center" role="status" aria-label="Cargando sesión">
        <Spinner className="size-6 text-muted-foreground" />
      </div>
    )
  }

  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <>{children}</>
}
