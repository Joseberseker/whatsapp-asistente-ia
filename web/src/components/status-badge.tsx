import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { EstadoRecordatorio } from '@/lib/types'

export const ESTADOS: Record<EstadoRecordatorio, { label: string; className: string }> = {
  pending: { label: 'Pendiente', className: 'border-warning/30 bg-warning/10 text-warning' },
  sent: { label: 'Enviado', className: 'border-success/30 bg-success/10 text-success' },
  failed: { label: 'Fallido', className: 'border-destructive/30 bg-destructive/10 text-destructive' },
  cancelled: { label: 'Cancelado', className: 'border-border bg-muted text-muted-foreground' },
}

export function StatusBadge({ status }: { status: EstadoRecordatorio }) {
  const { label, className } = ESTADOS[status]
  return (
    <Badge variant="outline" className={cn('font-medium', className)}>
      {label}
    </Badge>
  )
}
