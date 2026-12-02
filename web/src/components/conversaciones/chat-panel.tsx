import { ArrowLeft, MessageCircle, SendHorizontal } from 'lucide-react'
import { Fragment, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { nombreConversacion } from '@/components/conversaciones/conversation-list'
import { ErrorState } from '@/components/page'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { dayKey, formatDayLabel, formatPhone, formatTime, getInitials } from '@/lib/format'
import { useConversacion, useConversaciones } from '@/lib/queries'
import { cn } from '@/lib/utils'

export function ChatPlaceholder({ className }: { className?: string }) {
  return (
    <div className={cn('items-center justify-center', className)}>
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <MessageCircle />
          </EmptyMedia>
          <EmptyTitle className="text-base">Selecciona una conversación</EmptyTitle>
          <EmptyDescription>Elige un contacto de la lista para ver el historial.</EmptyDescription>
        </EmptyHeader>
      </Empty>
    </div>
  )
}

export function ChatPanel({
  negocioId,
  waId,
  className,
}: {
  negocioId: number
  waId: string
  className?: string
}) {
  const detalle = useConversacion(negocioId, waId)
  const lista = useConversaciones(negocioId)
  const resumen = lista.data?.find((c) => c.wa_id === waId)
  const nombre = resumen ? nombreConversacion(resumen) : formatPhone(waId)
  const enVentana = detalle.data?.en_ventana ?? resumen?.en_ventana
  const mensajes = detalle.data?.mensajes
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [waId, mensajes?.length])

  return (
    <section aria-label={`Chat con ${nombre}`} className={cn('min-h-0 flex-col', className)}>
      <header className="flex items-center gap-3 border-b px-4 py-3">
        <Button asChild variant="ghost" size="icon" className="md:hidden">
          <Link to={`/negocios/${negocioId}/conversaciones`} aria-label="Volver a la lista">
            <ArrowLeft />
          </Link>
        </Button>
        <Avatar className="size-9">
          <AvatarFallback className="text-xs font-medium">{getInitials(nombre)}</AvatarFallback>
        </Avatar>
        <div className="flex min-w-0 flex-1 flex-col">
          <h2 className="truncate text-sm font-medium">{nombre}</h2>
          <p className="truncate text-xs text-muted-foreground">{formatPhone(waId)}</p>
        </div>
        {enVentana !== undefined && (
          <Badge
            variant="outline"
            className={cn(
              'shrink-0 gap-1.5 font-normal',
              enVentana ? 'border-success/30 text-success' : 'text-muted-foreground',
            )}
          >
            <span
              className={cn('size-1.5 rounded-full', enVentana ? 'bg-primary' : 'bg-muted-foreground/60')}
              aria-hidden="true"
            />
            <span className="hidden sm:inline">
              {enVentana ? 'Ventana 24 h abierta' : 'Ventana 24 h cerrada'}
            </span>
            <span className="sm:hidden">{enVentana ? 'Abierta' : 'Cerrada'}</span>
          </Badge>
        )}
      </header>

      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto bg-muted/30 px-4 py-4">
        {detalle.error ? (
          <ErrorState
            error={detalle.error}
            onRetry={() => detalle.refetch()}
            title="No se pudo cargar la conversación"
          />
        ) : detalle.isLoading || !mensajes ? (
          <div className="flex flex-col gap-3">
            <Skeleton className="h-12 w-2/3 rounded-2xl" />
            <Skeleton className="ml-auto h-16 w-3/5 rounded-2xl" />
            <Skeleton className="h-10 w-1/2 rounded-2xl" />
            <Skeleton className="ml-auto h-12 w-2/3 rounded-2xl" />
          </div>
        ) : mensajes.length === 0 ? (
          <Empty>
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <MessageCircle />
              </EmptyMedia>
              <EmptyTitle className="text-base">Sin mensajes</EmptyTitle>
              <EmptyDescription>Esta conversación todavía no tiene historial.</EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : (
          <ol className="mx-auto flex max-w-3xl flex-col gap-2">
            {mensajes.map((m, i) => {
              const nuevoDia = i === 0 || dayKey(mensajes[i - 1].created_at) !== dayKey(m.created_at)
              const propio = m.role === 'assistant'
              return (
                <Fragment key={m.id}>
                  {nuevoDia && (
                    <li className="my-2 flex justify-center">
                      <span className="rounded-full bg-background px-3 py-1 text-xs text-muted-foreground shadow-xs">
                        {formatDayLabel(m.created_at)}
                      </span>
                    </li>
                  )}
                  <li className={cn('flex', propio ? 'justify-end' : 'justify-start')}>
                    <div
                      className={cn(
                        'flex max-w-[85%] flex-col gap-1 rounded-2xl px-3.5 py-2 sm:max-w-[75%]',
                        propio
                          ? 'rounded-br-sm border border-primary/25 bg-primary/15'
                          : 'rounded-bl-sm bg-card shadow-xs ring-1 ring-border',
                      )}
                    >
                      <span className="sr-only">{propio ? 'Asistente:' : 'Contacto:'}</span>
                      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">
                        {m.content}
                      </p>
                      <time
                        dateTime={m.created_at}
                        className="self-end text-[11px] text-muted-foreground"
                      >
                        {formatTime(m.created_at)}
                      </time>
                    </div>
                  </li>
                </Fragment>
              )
            })}
          </ol>
        )}
      </div>

      <footer className="border-t p-3">
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="flex items-center gap-2" tabIndex={0}>
              <Input
                disabled
                placeholder="Escribe un mensaje…"
                aria-label="Escribir mensaje (no disponible)"
              />
              <Button disabled size="icon" aria-label="Enviar">
                <SendHorizontal />
              </Button>
            </div>
          </TooltipTrigger>
          <TooltipContent>Próximamente: responder como humano</TooltipContent>
        </Tooltip>
      </footer>
    </section>
  )
}
