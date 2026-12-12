import { useState } from 'react'
import { ArrowDownLeft, ArrowUpRight, Banknote, CalendarDays, ChartNoAxesCombined, Eye, EyeOff, FileUp, Home, LogOut, Menu, PiggyBank, Settings2, Wallet, X } from 'lucide-react'

type Props = { user: { email: string }; onLogout: () => void }
const nav = [
  { label: 'Início', icon: Home }, { label: 'Lançamentos', icon: ArrowUpRight }, { label: 'Importar extrato', icon: FileUp },
  { label: 'Orçamento mensal', icon: ChartNoAxesCombined }, { label: 'Parcelas e contas', icon: CalendarDays },
  { label: 'Metas', icon: PiggyBank }, { label: 'Patrimônio e investimentos', icon: Wallet }, { label: 'Relatórios', icon: Banknote },
]
const now = new Date()
const monthLabel = new Intl.DateTimeFormat('pt-BR', { month: 'long', year: 'numeric' }).format(now)
const dayLabel = new Intl.DateTimeFormat('pt-BR', { weekday: 'long', day: '2-digit', month: 'long' }).format(now)

export function Shell({ user, onLogout }: Props) {
  const [hidden, setHidden] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const mask = hidden ? '••••••' : '—'
  return <div className="app-shell">
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
      <div className="sidebar-brand"><div className="brand-mark small">S</div><div><b>salom</b><span>FINANCE</span></div><button className="icon-button mobile-close" onClick={() => setMenuOpen(false)} aria-label="Fechar menu"><X size={18} /></button></div>
      <div className="workspace-label">SEU ESPAÇO</div>
      <nav aria-label="Navegação principal">{nav.map((item, index) => <button key={item.label} className={`nav-item ${index === 0 ? 'active' : ''}`} aria-current={index === 0 ? 'page' : undefined} onClick={() => setMenuOpen(false)}><item.icon size={18} strokeWidth={1.8} /><span>{item.label}</span>{index === 0 && <span className="nav-dot" />}</button>)}</nav>
      <div className="sidebar-bottom"><button className="nav-item"><Settings2 size={18} /><span>Configurações</span></button><div className="profile"><div className="avatar">{user.email.slice(0, 1).toUpperCase()}</div><div className="profile-email">{user.email}</div><button className="icon-button" onClick={onLogout} aria-label="Sair"><LogOut size={17} /></button></div></div>
    </aside>
    {menuOpen && <button className="sidebar-scrim" aria-label="Fechar menu" onClick={() => setMenuOpen(false)} />}
    <main className="main-area">
      <header className="topbar"><button className="icon-button mobile-menu" onClick={() => setMenuOpen(true)} aria-label="Abrir menu"><Menu size={20} /></button><div className="breadcrumbs"><span>Seu espaço</span><span className="crumb-sep">/</span><strong>Início</strong></div><div className="top-actions"><button className="period-button"><CalendarDays size={16} />{monthLabel}</button><button className="privacy-toggle" onClick={() => setHidden(!hidden)} aria-label={hidden ? 'Mostrar valores' : 'Ocultar valores'}>{hidden ? <Eye size={17} /> : <EyeOff size={17} />}<span>{hidden ? 'Mostrar' : 'Ocultar valores'}</span></button><button className="new-entry"><span>+</span><span>Novo lançamento</span></button></div></header>
      <div className="page-content"><div className="welcome-row"><div><p className="eyebrow">{dayLabel.toLocaleUpperCase('pt-BR')}</p><h1>Bom dia ☀️</h1><p className="muted">Uma visão tranquila do seu mês começa por aqui.</p></div><div className="month-select"><span>VISÃO DO MÊS</span><button>{monthLabel} <span>⌄</span></button></div></div>
        <section className="summary-grid" aria-label="Resumo do mês">{[
          { label: 'Patrimônio líquido', value: mask, icon: Wallet, tone: 'lavender', note: 'Contas e investimentos' },
          { label: 'Receitas do mês', value: mask, icon: ArrowDownLeft, tone: 'mint', note: 'Entradas confirmadas' },
          { label: 'Despesas do mês', value: mask, icon: ArrowUpRight, tone: 'peach', note: 'Saídas confirmadas' },
          { label: 'Sobra do mês', value: mask, icon: Banknote, tone: 'blue', note: 'Receitas menos despesas' },
        ].map((card) => <article className="summary-card" key={card.label}><div className={`summary-icon ${card.tone}`}><card.icon size={19} strokeWidth={1.8} /></div><p>{card.label}</p><strong>{card.value}</strong><span>{card.note}</span></article>)}</section>
        <section className="foundation-panel"><div className="panel-orbit"><div className="orbit-line" /><div className="orbit-center"><PiggyBank size={27} /></div><div className="orbit-dot dot-a" /><div className="orbit-dot dot-b" /><div className="orbit-dot dot-c" /></div><div className="panel-copy"><span className="panel-kicker">UM BOM COMEÇO</span><h2>Seu espaço está pronto.</h2><p>A base segura do Salom Finance está preparada. Na próxima fase, seus lançamentos vão dar vida a este resumo.</p><div className="panel-pills"><span><i className="pill-green" />Dados locais</span><span><i className="pill-blue" />Acesso protegido</span><span><i className="pill-lilac" />Valores privados</span></div></div><div className="panel-decoration">SF<span>✳</span></div></section>
        <div className="lower-grid"><section className="empty-card"><div className="card-heading"><div><span className="section-caption">SEU FLUXO</span><h3>Movimentação ao longo do mês</h3></div><button aria-label="Mais opções">···</button></div><div className="chart-placeholder"><div className="chart-grid-lines"><i /><i /><i /><i /></div><div className="chart-line"><span /><span /><span /><span /><span /><span /><span /><span /><span /><span /><span /><span /></div><div className="chart-labels"><span>01 dez</span><span>08 dez</span><span>15 dez</span><span>22 dez</span><span>31 dez</span></div><div className="chart-empty"><span>Seu gráfico aparecerá aqui</span><small>Quando houver movimentações no período</small></div></div></section><section className="empty-card category-card"><div className="card-heading"><div><span className="section-caption">PARA ONDE VAI</span><h3>Despesas por categoria</h3></div><button aria-label="Mais opções">···</button></div><div className="category-empty"><div className="donut"><span>—</span></div><p>Ainda sem categorias para mostrar</p><small>Registre seus gastos para acompanhar</small></div><div className="category-legend"><span><i />Moradia</span><span><i />Alimentação</span><span><i />Transporte</span><span><i />Outras</span></div></section></div>
        <footer className="page-footer"><span>SALOM FINANCE</span><span>Seus dados permanecem neste computador.</span></footer>
      </div>
    </main>
  </div>
}
