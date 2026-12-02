import {
  BellRing,
  LayoutDashboard,
  LogOut,
  MessagesSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Users,
  type LucideIcon,
} from 'lucide-react'
import { NavLink, useMatch } from 'react-router-dom'
import { BusinessSwitcher } from '@/components/business-switcher'
import { Logo } from '@/components/logo'
import { ThemeToggle } from '@/components/theme-toggle'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useAuth } from '@/lib/auth'
import { cn } from '@/lib/utils'

interface NavItem {
  label: string
  to: string
  icon: LucideIcon
  end?: boolean
}

const NAV: NavItem[] = [
  { label: 'Resumen', to: '', icon: LayoutDashboard, end: true },
  { label: 'Conversaciones', to: '/conversaciones', icon: MessagesSquare },
  { label: 'Recordatorios', to: '/recordatorios', icon: BellRing },
  { label: 'Clientes', to: '/clientes', icon: Users },
]

interface SidebarContentProps {
  collapsed?: boolean
  onToggleCollapsed?: () => void
  onNavigate?: () => void
}

export function SidebarContent({ collapsed, onToggleCollapsed, onNavigate }: SidebarContentProps) {
  const { user, signOut } = useAuth()
  const match = useMatch('/negocios/:id/*')
  const base = match ? `/negocios/${match.params.id}` : null

  return (
    <div className="flex h-full flex-col gap-4 p-3">
      <div className={cn('flex items-center gap-3 px-1 pt-1', collapsed && 'justify-center px-0')}>
        <Logo />
        {!collapsed && (
          <span className="text-sm font-semibold tracking-tight">Asistentes WhatsApp</span>
        )}
      </div>

      <BusinessSwitcher collapsed={collapsed} onNavigate={onNavigate} />

      <nav aria-label="Principal" className="flex flex-1 flex-col gap-1">
        {NAV.map((item) => {
          const link = (
            <NavLink
              to={base ? `${base}${item.to}` : '/'}
              end={item.end}
              onClick={onNavigate}
              aria-label={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                cn(
                  'flex h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium text-muted-foreground outline-none transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50',
                  isActive && 'bg-sidebar-accent text-sidebar-accent-foreground',
                  collapsed && 'size-10 justify-center px-0',
                )
              }
            >
              {({ isActive }) => (
                <>
                  <item.icon
                    className={cn('size-[18px] shrink-0', isActive && 'text-primary')}
                    aria-hidden="true"
                  />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </>
              )}
            </NavLink>
          )
          if (!collapsed) return <div key={item.label}>{link}</div>
          return (
            <Tooltip key={item.label}>
              <TooltipTrigger asChild>{link}</TooltipTrigger>
              <TooltipContent side="right">{item.label}</TooltipContent>
            </Tooltip>
          )
        })}
      </nav>

      <Separator />

      <div className={cn('flex flex-col gap-2', collapsed && 'items-center')}>
        {!collapsed && (
          <p className="truncate px-1 text-xs text-muted-foreground" title={user?.email}>
            {user?.email}
          </p>
        )}
        <div className={cn('flex items-center gap-1', collapsed && 'flex-col')}>
          <ThemeToggle side={collapsed ? 'right' : 'top'} />
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" size="icon" onClick={() => signOut()} aria-label="Cerrar sesión">
                <LogOut />
              </Button>
            </TooltipTrigger>
            <TooltipContent side={collapsed ? 'right' : 'top'}>Cerrar sesión</TooltipContent>
          </Tooltip>
          {onToggleCollapsed && (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={onToggleCollapsed}
                  aria-label={collapsed ? 'Expandir panel lateral' : 'Contraer panel lateral'}
                  className={cn(!collapsed && 'ml-auto')}
                >
                  {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
                </Button>
              </TooltipTrigger>
              <TooltipContent side={collapsed ? 'right' : 'top'}>
                {collapsed ? 'Expandir' : 'Contraer'}
              </TooltipContent>
            </Tooltip>
          )}
        </div>
      </div>
    </div>
  )
}
