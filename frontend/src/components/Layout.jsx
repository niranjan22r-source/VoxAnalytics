import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard, Database, MessageSquareText, History, FileText, Settings, Menu, X, Sun, Moon, Mic2
} from 'lucide-react'
import { useTheme } from '../context/ThemeContext'
import { useApp } from '../context/AppContext'

const nav = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/datasets', label: 'Datasets', icon: Database },
  { to: '/analytics', label: 'Analytics', icon: MessageSquareText },
  { to: '/history', label: 'Query History', icon: History },
  { to: '/reports', label: 'Reports', icon: FileText },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export default function Layout({ children }) {
  const [open, setOpen] = useState(false)
  const { theme, toggle } = useTheme()
  const { activeDataset } = useApp()
  const location = useLocation()

  return (
    <div className="min-h-screen bg-surface text-ink flex">
      {/* Mobile overlay */}
      {open && <div className="fixed inset-0 bg-black/30 z-30 lg:hidden" onClick={() => setOpen(false)} />}

      <aside className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-surface-alt border-r border-border flex flex-col transition-transform duration-200 ${open ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}>
        <div className="h-16 px-5 flex items-center justify-between border-b border-border">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-accent text-accent-fg flex items-center justify-center">
              <Mic2 size={18} strokeWidth={2.2} />
            </div>
            <div>
              <div className="font-semibold text-[15px] tracking-tight leading-none">VoxAnalytics</div>
              <div className="text-[11px] text-ink-faint mt-0.5">Voice-first analytics</div>
            </div>
          </div>
          <button className="lg:hidden btn-ghost p-1.5" onClick={() => setOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {nav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive ? 'bg-accent-soft text-accent' : 'text-ink-muted hover:text-ink hover:bg-surface'
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-border">
          <div className="text-[11px] uppercase tracking-wider text-ink-faint mb-1.5">Active dataset</div>
          <div className="text-sm font-medium truncate" title={activeDataset?.name || 'None selected'}>
            {activeDataset?.name || 'No dataset selected'}
          </div>
          {activeDataset && (
            <div className="text-xs text-ink-muted mt-0.5">{activeDataset.row_count?.toLocaleString()} rows · {activeDataset.column_count} cols</div>
          )}
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-16 px-4 sm:px-6 border-b border-border bg-surface-alt/80 backdrop-blur flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button className="lg:hidden btn-ghost p-2 -ml-2" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
            <div className="text-sm text-ink-muted hidden sm:block">
              {nav.find((n) => n.to === (location.pathname === '/' ? '/' : `/${location.pathname.split('/')[1]}`))?.label || 'VoxAnalytics'}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={toggle} className="btn-secondary px-3 py-2" aria-label="Toggle theme" title="Toggle theme">
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
              <span className="hidden sm:inline">{theme === 'dark' ? 'Light' : 'Dark'}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-auto">
          <div className="max-w-7xl mx-auto">{children}</div>
        </main>
      </div>
    </div>
  )
}
