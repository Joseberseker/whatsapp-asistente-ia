import { Check, ChevronsUpDown } from 'lucide-react'
import { useState } from 'react'
import { useMatch, useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Skeleton } from '@/components/ui/skeleton'
import { formatTipoNegocio, getInitials } from '@/lib/format'
import { useMe } from '@/lib/queries'
import { cn } from '@/lib/utils'

export function BusinessSwitcher({
  collapsed,
  onNavigate,
}: {
  collapsed?: boolean
  onNavigate?: () => void
}) {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const match = useMatch('/negocios/:id/*')
  const { data, isLoading } = useMe()

  if (isLoading) return <Skeleton className={cn('h-12 rounded-lg', collapsed && 'size-10')} />

  const negocios = data?.negocios ?? []
  const activo = negocios.find((n) => String(n.id) === match?.params.id)
  const seccion = match?.params['*']?.split('/')[0] ?? ''

  const seleccionar = (id: number) => {
    setOpen(false)
    navigate(`/negocios/${id}${seccion ? `/${seccion}` : ''}`)
    onNavigate?.()
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          role="combobox"
          aria-expanded={open}
          aria-label="Seleccionar negocio"
          className={cn(
            'flex w-full items-center gap-3 rounded-lg border border-sidebar-border bg-sidebar-accent/40 p-2 text-left outline-none transition-colors hover:bg-sidebar-accent focus-visible:ring-[3px] focus-visible:ring-ring/50',
            collapsed && 'size-10 justify-center p-0',
          )}
        >
          <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-secondary text-xs font-semibold">
            {activo ? getInitials(activo.nombre) : '?'}
          </span>
          {!collapsed && (
            <>
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="truncate text-sm font-medium leading-none">
                  {activo?.nombre ?? 'Elegir negocio'}
                </span>
                {activo ? (
                  <span className="truncate text-xs text-muted-foreground">
                    {formatTipoNegocio(activo.tipo)}
                  </span>
                ) : null}
              </span>
              <ChevronsUpDown className="size-4 shrink-0 text-muted-foreground" />
            </>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-72 p-0" align="start" side={collapsed ? 'right' : 'bottom'}>
        <Command>
          <CommandInput placeholder="Buscar negocio…" />
          <CommandList>
            <CommandEmpty>No hay negocios que coincidan.</CommandEmpty>
            <CommandGroup>
              {negocios.map((n) => (
                <CommandItem
                  key={n.id}
                  value={`${n.nombre} ${n.tipo}`}
                  onSelect={() => seleccionar(n.id)}
                  className="gap-2"
                >
                  <span className="min-w-0 flex-1 truncate">{n.nombre}</span>
                  <Badge variant="secondary" className="font-normal">
                    {formatTipoNegocio(n.tipo)}
                  </Badge>
                  <Check
                    className={cn('size-4', n.id === activo?.id ? 'opacity-100' : 'opacity-0')}
                  />
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  )
}
