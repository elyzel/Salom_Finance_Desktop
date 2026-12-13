import { lazy, Suspense, useState } from 'react'
import { ArrowUpRight, Banknote, CalendarDays, ChartNoAxesCombined, Eye, EyeOff, FileUp, Home, LogOut, Menu, PiggyBank, Settings2, Wallet, X } from 'lucide-react'
import { LedgerPage } from '@/features/ledger/LedgerPage'
import { AccountsPage } from '@/features/settings/AccountsPage'
import { ThemePicker } from '@/features/theme/ThemePicker'
import type { ThemeMode } from '@/lib/theme'
import { BrandLogo, LoadingScreen } from '@/components/BrandLogo'

const BudgetPage = lazy(() => import('@/features/budget/BudgetPage').then((module) => ({ default: module.BudgetPage })))
const HomePage = lazy(() => import('@/features/home/HomePage').then((module) => ({ default: module.HomePage })))
const ImportPage = lazy(() => import('@/features/imports/ImportPage').then((module) => ({ default: module.ImportPage })))

type Props = { user: { email: string }; onLogout: () => void; themeMode: ThemeMode; onThemeChange: (mode: ThemeMode) => Promise<void>; themeError: string }
const nav = [
  { label: 'Início', icon: Home }, { label: 'Lançamentos', icon: ArrowUpRight }, { label: 'Importar extrato', icon: FileUp },
  { label: 'Orçamento mensal', icon: ChartNoAxesCombined }, { label: 'Parcelas e contas', icon: CalendarDays },
  { label: 'Metas', icon: PiggyBank }, { label: 'Patrimônio e investimentos', icon: Wallet }, { label: 'Relatórios', icon: Banknote },
]
export function Shell({ user, onLogout, themeMode, onThemeChange, themeError }: Props) {
  const [hidden, setHidden] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [activePage, setActivePage] = useState('Início')
  const [entryPulse, setEntryPulse] = useState(0)
  return <div className="app-shell">
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
      <div className="sidebar-brand"><BrandLogo size={34} decorative className="sidebar-brand-logo" /><div><b>Salom</b><span>FINANCE</span></div><button className="icon-button mobile-close" onClick={() => setMenuOpen(false)} aria-label="Fechar menu"><X size={18} /></button></div>
      <div className="workspace-label">SEU ESPAÇO</div>
      <nav aria-label="Navegação principal">{nav.map((item) => <button key={item.label} className={`nav-item ${item.label === activePage ? 'active' : ''}`} aria-current={item.label === activePage ? 'page' : undefined} onClick={() => { setActivePage(item.label); setMenuOpen(false) }}><item.icon size={18} strokeWidth={1.8} /><span>{item.label}</span>{item.label === activePage && <span className="nav-dot" />}</button>)}</nav>
      <div className="sidebar-bottom"><button className={`nav-item ${activePage === 'Configurações' ? 'active' : ''}`} onClick={() => { setActivePage('Configurações'); setMenuOpen(false) }}><Settings2 size={18} /><span>Configurações</span></button><div className="profile"><div className="avatar">{user.email.slice(0, 1).toUpperCase()}</div><div className="profile-email">{user.email}</div><button className="icon-button" onClick={onLogout} aria-label="Sair"><LogOut size={17} /></button></div></div>
    </aside>
    {menuOpen && <button className="sidebar-scrim" aria-label="Fechar menu" onClick={() => setMenuOpen(false)} />}
    <main className="main-area">
      <header className="topbar"><button className="icon-button mobile-menu" onClick={() => setMenuOpen(true)} aria-label="Abrir menu"><Menu size={20} /></button><div className="breadcrumbs"><span>Seu espaço</span><span className="crumb-sep">/</span><strong>{activePage}</strong></div><div className="top-actions"><ThemePicker value={themeMode} onChange={onThemeChange} compact /><button className="privacy-toggle" onClick={() => setHidden(!hidden)} aria-label={hidden ? 'Mostrar valores' : 'Ocultar valores'}>{hidden ? <Eye size={17} /> : <EyeOff size={17} />}<span>{hidden ? 'Mostrar' : 'Ocultar valores'}</span></button><button className="new-entry" onClick={() => { setActivePage('Lançamentos'); setEntryPulse((value) => value + 1) }}><span>+</span><span>Novo lançamento</span></button></div>{themeError && <span className="sr-only" role="status" aria-live="polite">{themeError}</span>}</header>
      <Suspense fallback={<LoadingScreen delayed />}>{activePage === 'Início' ? <HomePage hiddenValues={hidden} onNewEntry={() => { setActivePage('Lançamentos'); setEntryPulse((value) => value + 1) }} onManageBudget={() => setActivePage('Orçamento mensal')} /> : activePage === 'Lançamentos' ? <LedgerPage createPulse={entryPulse} onManageAccounts={() => setActivePage('Configurações')} hiddenValues={hidden} /> : activePage === 'Importar extrato' ? <ImportPage hiddenValues={hidden} /> : activePage === 'Orçamento mensal' ? <BudgetPage hiddenValues={hidden} /> : activePage === 'Configurações' ? <AccountsPage themeMode={themeMode} onThemeChange={onThemeChange} themeError={themeError} /> : <div className="page-content"><section className="foundation-panel"><div className="panel-copy"><span className="panel-kicker">PRÓXIMA ETAPA</span><h2>{activePage}</h2><p>Esta área será ativada em uma fase seguinte do Salom Finance.</p></div></section></div>}</Suspense>
    </main>
  </div>
}
