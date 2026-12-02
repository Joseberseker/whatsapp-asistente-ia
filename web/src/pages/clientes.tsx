import { Search, SearchX, UserX } from 'lucide-react'
import { useMemo, useState } from 'react'
import { ErrorState, PageContainer, PageHeader } from '@/components/page'
import { Badge } from '@/components/ui/badge'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useNegocio } from '@/hooks/use-negocio'
import { formatDateTime, formatPaso, formatPhone } from '@/lib/format'
import { useClientes } from '@/lib/queries'

export default function ClientesPage() {
  const negocio = useNegocio()
  const { data, isLoading, error, refetch } = useClientes(negocio.id)
  const [search, setSearch] = useState('')

  const filtrados = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!data || !q) return data ?? []
    return data.filter((c) =>
      [c.nombre, c.email, c.numero_documento, c.tipo_documento, c.wa_id, formatPhone(c.wa_id)]
        .filter(Boolean)
        .some((v) => v!.toLowerCase().includes(q)),
    )
  }, [data, search])

  return (
    <PageContainer>
      <PageHeader
        title="Clientes"
        description="Personas registradas por el asistente en este negocio."
      />

      <div className="relative max-w-sm">
        <Search
          className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por nombre, documento o correo…"
          aria-label="Buscar clientes"
          className="pl-9"
        />
      </div>

      {error ? (
        <ErrorState
          error={error}
          onRetry={() => refetch()}
          title="No se pudieron cargar los clientes"
        />
      ) : isLoading ? (
        <div className="flex flex-col gap-2 rounded-xl border p-4">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : filtrados.length === 0 ? (
        <Empty className="border">
          <EmptyHeader>
            <EmptyMedia variant="icon">{search ? <SearchX /> : <UserX />}</EmptyMedia>
            <EmptyTitle>{search ? 'Sin resultados' : 'Aún no hay clientes'}</EmptyTitle>
            <EmptyDescription>
              {search
                ? 'Prueba con otro nombre, documento o correo.'
                : negocio.requiere_registro
                  ? 'Los clientes aparecerán aquí cuando inicien su registro por WhatsApp.'
                  : 'Este negocio no requiere registro de clientes.'}
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <div className="rounded-xl border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Documento</TableHead>
                <TableHead>Nombre</TableHead>
                <TableHead>Correo</TableHead>
                <TableHead>Registro</TableHead>
                <TableHead>Fecha de registro</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtrados.map((c) => (
                <TableRow key={c.wa_id}>
                  <TableCell className="tabular-nums">
                    {c.numero_documento ? (
                      <>
                        <span className="text-muted-foreground">{c.tipo_documento ?? ''}</span>{' '}
                        {c.numero_documento}
                      </>
                    ) : (
                      <span className="text-muted-foreground">
                        {c.tipo_documento ?? '—'}
                      </span>
                    )}
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-col">
                      <span className="font-medium">{c.nombre ?? 'Sin nombre'}</span>
                      <span className="text-xs text-muted-foreground">{formatPhone(c.wa_id)}</span>
                    </div>
                  </TableCell>
                  <TableCell className="text-muted-foreground">{c.email ?? '—'}</TableCell>
                  <TableCell>
                    {c.paso === 'listo' ? (
                      <Badge variant="outline" className="border-success/30 bg-success/10 font-medium text-success">
                        Registrado
                      </Badge>
                    ) : (
                      <Badge variant="outline" className="border-warning/30 bg-warning/10 font-medium text-warning">
                        En registro: {formatPaso(c.paso)}
                      </Badge>
                    )}
                  </TableCell>
                  <TableCell className="tabular-nums">{formatDateTime(c.registrado_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </PageContainer>
  )
}
