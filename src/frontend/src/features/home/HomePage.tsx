import { useEffect, useState } from 'react'
import { ArrowDownLeft, ArrowUpRight, Banknote, CalendarClock, ChartNoAxesCombined, CircleAlert, Wallet } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '@/lib/api'

type Dashboard = {
  period: string; account_balance_cents: number; income_cents: number; expense_cents: number; surplus_cents: number
  budget: { fixed_income_cents: number; fixed_expenses: { name: string; planned_cents: number }[]; planned_investment_cents: number; fixed_expenses_planned_cents: number; planned_expenses_cents: number; planned_surplus_cents: number; actual_expenses_cents: number; expense_percent: number | null }
  daily: { date: string; income_cents: number; expense_cents: number }[]
  categories: { name: string; value_cents: number }[]
  upcoming: { id: number; kind: string; entry_date: string; amount_cents: number; description: string }[]
  installments: { id: string; description: string; amount_cents: number; next_date: string; final_date: string; next_number: number | null; total: number | null; pending_count: number }[]
}

const today = new Date()
const currentMonth = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
function money(cents: number) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(cents / 100) }
function dateBR(value: string) { return new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: 'short' }).format(new Date(`${value}T12:00:00`)) }
function monthName(value: string) { return new Intl.DateTimeFormat('pt-BR', { month: 'long', year: 'numeric' }).format(new Date(`${value}-15T12:00:00`)) }

export function HomePage({ hiddenValues, onNewEntry, onManageBudget }: { hiddenValues: boolean; onNewEntry: () => void; onManageBudget: () => void }) {
  const [period, setPeriod] = useState(currentMonth)
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    api<Dashboard>(`/api/dashboard?period=${period}`).then((result) => { if (active) setData(result) })
      .catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'Não foi possível carregar o painel.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [period])
  const show = (cents: number) => hiddenValues ? '••••••' : money(cents)
  const chart = (data?.daily || []).map((item) => ({ ...item, label: dateBR(item.date), income: item.income_cents / 100, expenses: item.expense_cents / 100 }))
  const actualPercent = data?.budget.fixed_expenses_planned_cents ? Math.min(100, (data.expense_cents / data.budget.fixed_expenses_planned_cents) * 100) : 0
  const plannedPercent = data?.budget.fixed_income_cents ? Math.min(100, (data.budget.fixed_expenses_planned_cents / data.budget.fixed_income_cents) * 100) : 0

  return <div className="page-content home-page">
    <div className="welcome-row"><div><p className="eyebrow">VISÃO GERAL</p><h1>Seu mês, com clareza.</h1><p className="muted">Acompanhe suas movimentações e o que planejou para {monthName(period)}.</p></div><label className="month-select"><span>VISÃO DO MÊS</span><input aria-label="Mês do painel" type="month" value={period} onChange={(event) => setPeriod(event.target.value)} /></label></div>
    {error && <div className="ledger-error" role="alert">{error}</div>}{loading && <p className="dashboard-loading" role="status">Atualizando seus dados…</p>}
    {data && <>
      <section className="summary-grid" aria-label="Resumo do mês">
        {[{ label: 'Saldo em contas', value: data.account_balance_cents, icon: Wallet, tone: 'lavender', note: 'Saldos atuais das contas' }, { label: 'Receitas confirmadas', value: data.income_cents, icon: ArrowDownLeft, tone: 'mint', note: 'Lançamentos realizados' }, { label: 'Despesas confirmadas', value: data.expense_cents, icon: ArrowUpRight, tone: 'peach', note: 'Transferências não incluídas' }, { label: 'Sobra realizada', value: data.surplus_cents, icon: Banknote, tone: 'blue', note: 'Receitas menos despesas' }].map((card) => <article className="summary-card" key={card.label}><div className={`summary-icon ${card.tone}`}><card.icon size={19} strokeWidth={1.8} /></div><p>{card.label}</p><strong>{show(card.value)}</strong><span>{card.note}</span></article>)}
      </section>
      <section className="dashboard-grid">
        <article className="dashboard-card chart-card"><div className="card-heading"><div><span className="section-caption">FLUXO DO MÊS</span><h3>Receitas e despesas por dia</h3></div><div className="chart-legend"><span><i className="legend-income" />Receitas</span><span><i className="legend-expense" />Despesas</span></div></div>
          {chart.length ? <div className="dashboard-chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chart} margin={{ top: 12, right: 8, bottom: 0, left: -16 }}><defs><linearGradient id="incomeFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--chart-series-1)" stopOpacity={0.2} /><stop offset="100%" stopColor="var(--chart-series-1)" stopOpacity={0} /></linearGradient><linearGradient id="expenseFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--chart-series-2)" stopOpacity={0.18} /><stop offset="100%" stopColor="var(--chart-series-2)" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="var(--border)" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="label" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} axisLine={false} tickLine={false} minTickGap={16} /><YAxis tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} axisLine={false} tickLine={false} tickFormatter={(value: number) => `R$${value}`} /><Tooltip formatter={(value) => hiddenValues ? '••••••' : money(Number(value) * 100)} labelStyle={{ color: 'var(--text)' }} contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 8 }} /><Area type="monotone" dataKey="income" name="Receitas" stroke="var(--chart-series-1)" fill="url(#incomeFill)" strokeWidth={2} /><Area type="monotone" dataKey="expenses" name="Despesas" stroke="var(--chart-series-2)" fill="url(#expenseFill)" strokeWidth={2} /></AreaChart></ResponsiveContainer></div> : <div className="dashboard-empty"><ChartNoAxesCombined size={22} /><strong>Seu gráfico aparecerá aqui</strong><span>Registre receitas e despesas realizadas neste mês.</span><button className="text-button" onClick={onNewEntry}>Adicionar lançamento</button></div>}
        </article>
        <article className="dashboard-card budget-widget"><div className="card-heading"><div><span className="section-caption">PLANEJAMENTO</span><h3>Previsto x realizado</h3></div><button className="text-button" onClick={onManageBudget}>Ver orçamento</button></div>
          {data.budget.fixed_income_cents ? <>{data.budget.fixed_expenses_planned_cents ? <><div className="budget-widget-numbers"><span>Despesas realizadas · previsto fixo</span><strong>{show(data.expense_cents)} <small>de {show(data.budget.fixed_expenses_planned_cents)}</small></strong></div><div className="budget-progress-track" role="progressbar" aria-label="Despesas realizadas em comparação com despesas fixas planejadas" aria-valuenow={Math.round(actualPercent)} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${actualPercent}%` }} /></div><div className="budget-widget-meta"><span>Plano fixo: {hiddenValues ? '••••••' : `${plannedPercent.toFixed(0)}% da renda`}</span><span>Realizado: {hiddenValues ? '••••••' : `${actualPercent.toFixed(0)}%`}</span></div></> : <div className="dashboard-empty compact"><strong>Sem despesas fixas planejadas</strong><span>Adicione contas fixas para comparar o orçamento com as despesas realizadas.</span></div>}<p className="budget-widget-foot">Sobra planejada <b>{show(data.budget.planned_surplus_cents)}</b></p><p className="budget-widget-foot budget-investment-note">Investimento planejado <b>{show(data.budget.planned_investment_cents)}</b></p></> : <div className="dashboard-empty compact"><strong>Defina seu orçamento</strong><span>Informe a renda e as despesas fixas para comparar o plano com o mês.</span></div>}
        </article>
        <article className="dashboard-card category-widget"><div className="card-heading"><div><span className="section-caption">GASTOS</span><h3>Despesas por categoria</h3></div></div>{data.categories.length ? <div className="category-bars">{data.categories.map((item, index) => { const max = data.categories[0].value_cents || 1; return <div className="category-bar-row" key={item.name}><div><span>{item.name}</span><strong>{show(item.value_cents)}</strong></div><div className="category-bar-track"><i className={`series-${(index % 4) + 1}`} style={{ width: `${Math.max(3, (item.value_cents / max) * 100)}%` }} /></div></div> })}</div> : <div className="dashboard-empty compact"><strong>Ainda sem despesas</strong><span>Os gastos realizados vão aparecer por categoria.</span></div>}</article>
        <article className="dashboard-card agenda-widget"><div className="card-heading"><div><span className="section-caption">PRÓXIMOS COMPROMISSOS</span><h3>Agendamentos e parcelas</h3></div><CalendarClock size={17} /></div>{data.upcoming.length || data.installments.length ? <><div className="agenda-list">{data.upcoming.map((item) => <div className="agenda-row" key={item.id}><span className="agenda-date">{dateBR(item.entry_date)}</span><div><strong>{item.description}</strong><small>{item.kind}</small></div><b>{show(item.amount_cents)}</b></div>)}</div>{data.installments.length > 0 && <div className="agenda-installments"><span className="section-caption">PARCELAS ATIVAS</span>{data.installments.map((item) => <div className="agenda-row" key={item.id}><span className="agenda-date">{dateBR(item.next_date)}</span><div><strong>{item.description}</strong><small>Próxima {item.next_number}/{item.total} · termina {dateBR(item.final_date)}</small></div><b>{show(item.amount_cents)}</b></div>)}</div>}</> : <div className="dashboard-empty compact"><strong>Nenhum compromisso próximo</strong><span>Seus agendamentos e parcelas aparecerão aqui.</span></div>}</article>
      </section>
      {!data.budget.fixed_income_cents && <p className="dashboard-tip"><CircleAlert size={15} /> Para ver o comparativo de orçamento, preencha a renda fixa na página Orçamento mensal.</p>}
    </>}
    <footer className="page-footer"><span>SALOM FINANCE</span><span>Agendamentos e transferências não entram no saldo realizado do mês.</span></footer>
  </div>
}
