import { AlertCircle } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { Logo } from '@/components/logo'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Spinner } from '@/components/ui/spinner'
import { useAuth } from '@/lib/auth'
import { isDemoMode } from '@/lib/supabase'
import { cn } from '@/lib/utils'

const MUESTRA: { propio: boolean; texto: string }[] = [
  { propio: false, texto: 'Hola, ¿tienen cupo para un corte hoy?' },
  { propio: true, texto: 'Claro. Hoy a las 4:30 p. m. tengo disponible. ¿Te la agendo?' },
  { propio: false, texto: 'Sí, por favor' },
]

export default function LoginPage() {
  const { user, loading, signIn } = useAuth()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (!loading && user) {
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from && from !== '/login' ? from : '/'} replace />
  }

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await signIn(email.trim(), password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No fue posible iniciar sesión.')
      setSubmitting(false)
    }
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <aside className="hidden flex-col justify-between border-r bg-sidebar p-12 lg:flex">
        <div className="flex items-center gap-3">
          <Logo />
          <span className="text-sm font-semibold tracking-tight">Asistentes WhatsApp</span>
        </div>

        <div className="flex max-w-md flex-col gap-10">
          <h2 className="text-balance text-4xl font-semibold leading-tight tracking-tight">
            Cada conversación de tus negocios, en un solo lugar.
          </h2>
          <div className="flex flex-col gap-2" aria-hidden="true">
            {MUESTRA.map((m) => (
              <div
                key={m.texto}
                className={cn(
                  'max-w-[80%] rounded-2xl px-4 py-2.5 text-sm',
                  m.propio
                    ? 'self-end rounded-br-sm border border-primary/25 bg-primary/15'
                    : 'self-start rounded-bl-sm bg-card ring-1 ring-border',
                )}
              >
                {m.texto}
              </div>
            ))}
          </div>
        </div>

        <p className="text-xs text-muted-foreground">Panel de operación</p>
      </aside>

      <main className="flex items-center justify-center p-6">
        <div className="flex w-full max-w-sm flex-col gap-8">
          <div className="flex flex-col gap-4">
            <Logo className="size-11 lg:hidden" />
            <div className="flex flex-col gap-1.5">
              <h1 className="text-2xl font-semibold tracking-tight">Iniciar sesión</h1>
              <p className="text-sm text-muted-foreground">
                Ingresa con tu cuenta para administrar tus asistentes.
              </p>
            </div>
          </div>

          <form onSubmit={onSubmit} className="flex flex-col gap-5" noValidate={false}>
            {error && (
              <Alert variant="destructive" role="alert">
                <AlertCircle />
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <div className="flex flex-col gap-2">
              <Label htmlFor="email">Correo electrónico</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="tu@correo.com"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={submitting}
                aria-invalid={!!error}
              />
            </div>

            <div className="flex flex-col gap-2">
              <Label htmlFor="password">Contraseña</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
                aria-invalid={!!error}
              />
            </div>

            <Button type="submit" size="lg" disabled={submitting}>
              {submitting && <Spinner data-icon="inline-start" />}
              {submitting ? 'Ingresando…' : 'Ingresar'}
            </Button>
          </form>

          <p className="text-center text-xs text-muted-foreground">
            {isDemoMode
              ? 'Modo demostración: cualquier credencial funciona.'
              : 'El acceso es solo por invitación. ¿Sin cuenta? Contacta a tu administrador.'}
          </p>
        </div>
      </main>
    </div>
  )
}
