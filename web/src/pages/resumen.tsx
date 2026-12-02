import {
  Activity,
  CheckCheck,
  Clock,
  MessageSquare,
  TriangleAlert,
  UserCheck,
  Users,
  type LucideIcon,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from 'recharts'
import { ErrorState, PageContainer, PageHeader } from '@/components/page'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '@/components/ui/chart'
import { Skeleton } from '@/components/ui/skeleton'
import { useNegocio } from '@/hooks/use-negocio'
import { formatChartDay, formatNumber, formatTipoNegocio } from '@/lib/format'
import { useResumen } from '@/lib/queries'
import { cn } from '@/lib/utils'

function KpiCard({
  label,
  value,
  icon: Icon,
  valueClassName,
}: {
  label: string
  value: number
  icon: LucideIcon
  valueClassName?: string
}) {
  return (
    <Card className="gap-3 py-5">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardDescription>{label}</CardDescription>
        <Icon className="size-4 text-muted-foreground" aria-hidden="true" />
      </CardHeader>
      <CardContent>
        <p className={cn('text-3xl font-semibold tabular-nums tracking-tight', valueClassName)}>
          {formatNumber(value)}
        </p>
      </CardContent>
    </Card>
  )
}

function KpiSkeleton({ count }: { count: number }) {
  return Array.from({ length: count }, (_, i) => <Skeleton key={i} className="h-[108px] rounded-xl" />)
}

const chartConfig = {
  n: { label: 'Mensajes', color: 'var(--primary)' },
} satisfies ChartConfig

export default function ResumenPage() {
  const negocio = useNegocio()
  const { data, isLoading, error, refetch } = useResumen(negocio.id)

  const chartData = data?.mensajes_por_dia.map((d) => ({
    ...d,
    etiqueta: formatChartDay(d.dia).corto,
    largo: formatChartDay(d.dia).largo,
  }))

  return (
    <PageContainer>
      <PageHeader
        title="Resumen"
        description={
          <span className="inline-flex items-center gap-2">
            {negocio.nombre}
            <Badge variant="secondary" className="font-normal">
              {formatTipoNegocio(negocio.tipo)}
            </Badge>
          </span>
        }
      />

      {error ? (
        <ErrorState error={error} onRetry={() => refetch()} />
      ) : (
        <>
          <section aria-label="Actividad" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {isLoading || !data ? (
              <KpiSkeleton count={4} />
            ) : (
              <>
                <KpiCard label="Mensajes" value={data.mensajes} icon={MessageSquare} />
                <KpiCard label="Contactos" value={data.contactos} icon={Users} />
                <KpiCard label="Activos en 24 h" value={data.contactos_activos_24h} icon={Activity} />
                <KpiCard
                  label="Clientes registrados"
                  value={data.clientes_registrados}
                  icon={UserCheck}
                />
              </>
            )}
          </section>

          <section aria-label="Recordatorios" className="flex flex-col gap-3">
            <h2 className="text-sm font-medium text-muted-foreground">Recordatorios</h2>
            <div className="grid gap-4 sm:grid-cols-3">
              {isLoading || !data ? (
                <KpiSkeleton count={3} />
              ) : (
                <>
                  <KpiCard label="Pendientes" value={data.recordatorios.pending} icon={Clock} />
                  <KpiCard label="Enviados" value={data.recordatorios.sent} icon={CheckCheck} />
                  <KpiCard
                    label="Fallidos"
                    value={data.recordatorios.failed}
                    icon={TriangleAlert}
                    valueClassName={data.recordatorios.failed > 0 ? 'text-destructive' : undefined}
                  />
                </>
              )}
            </div>
          </section>

          <Card>
            <CardHeader>
              <CardTitle>Mensajes por día</CardTitle>
              <CardDescription>Últimos 7 días</CardDescription>
            </CardHeader>
            <CardContent>
              {isLoading || !chartData ? (
                <Skeleton className="h-64 w-full" />
              ) : (
                <ChartContainer config={chartConfig} className="h-64 w-full">
                  <BarChart data={chartData} margin={{ left: -16, right: 4, top: 8 }}>
                    <CartesianGrid vertical={false} />
                    <XAxis
                      dataKey="etiqueta"
                      tickLine={false}
                      axisLine={false}
                      tickMargin={10}
                    />
                    <YAxis tickLine={false} axisLine={false} width={44} allowDecimals={false} />
                    <ChartTooltip
                      cursor={{ fill: 'var(--muted)', opacity: 0.4 }}
                      content={
                        <ChartTooltipContent
                          labelFormatter={(_, payload) => payload?.[0]?.payload?.largo ?? ''}
                        />
                      }
                    />
                    <Bar dataKey="n" fill="var(--color-n)" radius={[6, 6, 0, 0]} maxBarSize={48} />
                  </BarChart>
                </ChartContainer>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </PageContainer>
  )
}
