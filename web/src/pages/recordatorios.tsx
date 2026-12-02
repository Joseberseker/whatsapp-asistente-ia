import { BellOff, X } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { ErrorState, PageContainer, PageHeader } from '@/components/page'
import { StatusBadge } from '@/components/status-badge'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useNegocio } from '@/hooks/use-negocio'
import { formatDateTime, formatPhone } from '@/lib/format'
import { useCancelarRecordatorio, useConversaciones, useRecordatorios } from '@/lib/queries'
import type { EstadoRecordatorio, Recordatorio } from '@/lib/types'

const FILTROS: { value: 'todos' | EstadoRecordatorio; label: string }[] = [
  { value: 'todos', label: 'Todos' },
  { value: 'pending', label: 'Pendientes' },
  { value: 'sent', label: 'Enviados' },
  { value: 'failed', label: 'Fallidos' },
  { value: 'cancelled', label: 'Cancelados' },
]

const esFiltro = (v: string | null): v is (typeof FILTROS)[number]['value'] =>
  FILTROS.some((f) => f.value === v)

export default function RecordatoriosPage() {
  const negocio = useNegocio()
  const [params, setParams] = useSearchParams()
  const param = params.get('estado')
  const filtro = esFiltro(param) ? param : 'todos'
  const estado = filtro === 'todos' ? undefined : filtro

  const { data, isLoading, error, refetch } = useRecordatorios(negocio.id, estado)
  const conversaciones = useConversaciones(negocio.id)
  const cancelar = useCancelarRecordatorio(negocio.id)
  const [objetivo, setObjetivo] = useState<Recordatorio | null>(null)

  const nombres = useMemo(() => {
    const map = new Map<string, string>()
    for (const c of conversaciones.data ?? []) {
      const nombre = c.cliente || c.name
      if (nombre) map.set(c.wa_id, nombre)
    }
    return map
  }, [conversaciones.data])

  const confirmarCancelacion = () => {
    if (!objetivo) return
    cancelar.mutate(objetivo.id, {
      onSuccess: (res) => {
        toast.success(res.resultado)
        setObjetivo(null)
      },
      onError: (err) => {
        toast.error(err instanceof Error ? err.message : 'No se pudo cancelar el recordatorio')
        setObjetivo(null)
      },
    })
  }

  return (
    <PageContainer>
      <PageHeader
        title="Recordatorios"
        description="Mensajes programados que el asistente enviará a tus contactos."
      />

      <Tabs
        value={filtro}
        onValueChange={(v) => setParams(v === 'todos' ? {} : { estado: v }, { replace: true })}
      >
        <TabsList className="h-auto flex-wrap justify-start">
          {FILTROS.map((f) => (
            <TabsTrigger key={f.value} value={f.value}>
              {f.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {error ? (
        <ErrorState
          error={error}
          onRetry={() => refetch()}
          title="No se pudieron cargar los recordatorios"
        />
      ) : isLoading ? (
        <div className="flex flex-col gap-2 rounded-xl border p-4">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : !data || data.length === 0 ? (
        <Empty className="border">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <BellOff />
            </EmptyMedia>
            <EmptyTitle>No hay recordatorios</EmptyTitle>
            <EmptyDescription>
              {estado
                ? 'No hay recordatorios con este estado.'
                : 'Los recordatorios que programe el asistente aparecerán aquí.'}
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <div className="rounded-xl border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-16">#</TableHead>
                <TableHead>Contacto</TableHead>
                <TableHead>Texto</TableHead>
                <TableHead>Programado para</TableHead>
                <TableHead>Estado</TableHead>
                <TableHead className="w-28 text-right">
                  <span className="sr-only">Acciones</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((r) => {
                const nombre = nombres.get(r.wa_id)
                return (
                  <TableRow key={r.id}>
                    <TableCell className="tabular-nums text-muted-foreground">{r.id}</TableCell>
                    <TableCell>
                      <div className="flex flex-col">
                        <span className="font-medium">{nombre ?? formatPhone(r.wa_id)}</span>
                        {nombre && (
                          <span className="text-xs text-muted-foreground">{formatPhone(r.wa_id)}</span>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="min-w-64 whitespace-normal">
                      <span className="line-clamp-2 max-w-md" title={r.text}>
                        {r.text}
                      </span>
                    </TableCell>
                    <TableCell className="tabular-nums">{formatDateTime(r.due_at)}</TableCell>
                    <TableCell>
                      <div className="flex flex-col items-start gap-1">
                        <StatusBadge status={r.status} />
                        {r.status === 'sent' && r.sent_at && (
                          <span className="text-xs text-muted-foreground">
                            {formatDateTime(r.sent_at)}
                          </span>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="text-right">
                      {r.status === 'pending' && (
                        <Button variant="ghost" size="sm" onClick={() => setObjetivo(r)}>
                          <X data-icon="inline-start" />
                          Cancelar
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </div>
      )}

      <AlertDialog
        open={!!objetivo}
        onOpenChange={(open) => {
          if (!open && !cancelar.isPending) setObjetivo(null)
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>¿Cancelar este recordatorio?</AlertDialogTitle>
            <AlertDialogDescription>
              {objetivo
                ? `El recordatorio #${objetivo.id} programado para ${formatDateTime(objetivo.due_at)} no se enviará. Esta acción no se puede deshacer.`
                : null}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={cancelar.isPending}>Volver</AlertDialogCancel>
            <AlertDialogAction
              disabled={cancelar.isPending}
              onClick={(e) => {
                e.preventDefault()
                confirmarCancelacion()
              }}
            >
              {cancelar.isPending && <Spinner data-icon="inline-start" />}
              Cancelar recordatorio
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  )
}
