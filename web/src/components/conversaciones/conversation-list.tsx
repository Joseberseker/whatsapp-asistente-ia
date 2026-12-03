import { Inbox, Search, SearchX } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorState } from '@/components/page'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { formatPhone, formatRelative, getInitials } from '@/lib/format'
import { useConversaciones } from '@/lib/queries'
import type { Conversacion } from '@/lib/types'
import { cn } from '@/lib/utils'

export function nombreConversacion(c: Pick<Conversacion, 'cliente' | 'name' | 'wa_id'>): string {
  return c.cliente || c.name || formatPhone(c.wa_id)
}

export function ConversationList({
  negocioId,
  selected,
  className,
}: {
  negocioId: number
  selected?: string
  className?: string
}) {
  const [search, setSearch] = useState('')
  const { data, isLoading, error, refetch } = useConversaciones(negocioId, { poll: true })

  const filtradas = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!data || !q) return data ?? []
    return data.filter((c) =>
      [c.cliente, c.name, c.wa_id, formatPhone(c.wa_id), c.ultimo_mensaje]
        .filter(Boolean)
        .some((v) => v!.toLowerCase().includes(q)),
    )
  }, [data, search])

  return (
    <section aria-label="Lista de conversaciones" className={cn('min-h-0 flex-col', className)}>
      <div className="relative border-b p-3">
        <Search
          className="pointer-events-none absolute left-6 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar conversación…"
          aria-label="Buscar conversación"
          className="pl-9"
        />
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {error ? (
          <div className="p-3">
            <ErrorState error={error} onRetry={() => refetch()} title="No se pudieron cargar las conversaciones" />
          </div>
        ) : isLoading ? (
          <ul className="flex flex-col">
            {Array.from({ length: 6 }, (_, i) => (
              <li key={i} className="flex items-center gap-3 px-4 py-3">
                <Skeleton className="size-10 shrink-0 rounded-full" />
                <div className="flex flex-1 flex-col gap-2">
                  <Skeleton className="h-3.5 w-1/2" />
                  <Skeleton className="h-3 w-4/5" />
                </div>
              </li>
            ))}
          </ul>
        ) : filtradas.length === 0 ? (
          <Empty>
            <EmptyHeader>
              <EmptyMedia variant="icon">{search ? <SearchX /> : <Inbox />}</EmptyMedia>
              <EmptyTitle className="text-base">
                {search ? 'Sin resultados' : 'Aún no hay conversaciones'}
              </EmptyTitle>
              <EmptyDescription>
                {search
                  ? 'Prueba con otro nombre, número o texto.'
                  : 'Cuando alguien escriba a este número, aparecerá aquí.'}
              </EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : (
          <ul className="flex flex-col">
            {filtradas.map((c) => {
              const nombre = nombreConversacion(c)
              const activa = c.wa_id === selected
              return (
                <li key={c.wa_id}>
                  <Link
                    to={`/negocios/${negocioId}/conversaciones/${encodeURIComponent(c.wa_id)}`}
                    aria-current={activa ? 'page' : undefined}
                    className={cn(
                      'flex items-center gap-3 border-l-2 border-transparent px-4 py-3 outline-none transition-colors hover:bg-accent focus-visible:bg-accent',
                      activa && 'border-l-primary bg-accent',
                    )}
                  >
                    <Avatar className="size-10">
                      <AvatarFallback className="text-xs font-medium">
                        {getInitials(nombre)}
                      </AvatarFallback>
                    </Avatar>
                    <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="truncate text-sm font-medium">{nombre}</span>
                        <span className="shrink-0 text-xs text-muted-foreground">
                          {formatRelative(c.last_inbound_at)}
                        </span>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm text-muted-foreground">
                          {c.ultimo_mensaje ?? 'Sin mensajes'}
                        </span>
                        {c.modo === 'humano' && (
                          <span className="shrink-0 rounded-full bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-medium text-sky-700 dark:text-sky-300">
                            Humano
                          </span>
                        )}
                        {c.en_ventana && (
                          <span
                            className="size-2 shrink-0 rounded-full bg-primary"
                            role="img"
                            aria-label="Ventana de 24 h abierta"
                            title="Ventana de 24 h abierta"
                          />
                        )}
                      </div>
                    </div>
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </section>
  )
}
