import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Plus, Save, Trash2 } from 'lucide-react'
import { api } from '@/lib/api'

type Expense = { id?: number; name: string; planned_cents: number }
type Budget = { fixed_income_cents: number; fixed_expenses: Expense[]; planned_investment_cents: number }

const today = new Date()
const localMonth = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
const emptyBudget: Budget = { fixed_income_cents: 0, fixed_expenses: [], planned_investment_cents: 0 }
function money(cents: number) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(cents / 100) }
function toCents(value: string) {
  const clean = value.trim().replace(/\./g, '').replace(',', '.')
  if (!/^\d+(\.\d{0,2})?$/.test(clean)) return null
  const [whole, fraction = ''] = clean.split('.')
  const cents = Number(whole) * 100 + Number((fraction + '00').slice(0, 2))
  return Number.isSafeInteger(cents) && cents >= 0 ? cents : null
}
function fromCents(value: number) { return (value / 100).toFixed(2).replace('.', ',') }

export function BudgetPage({ hiddenValues }: { hiddenValues: boolean }) {
  const [period, setPeriod] = useState(localMonth)
  const [budget, setBudget] = useState<Budget>(emptyBudget)
  const [income, setIncome] = useState('')
  const [investment, setInvestment] = useState('')
  const [draftName, setDraftName] = useState('')
  const [draftAmount, setDraftAmount] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const fixedTotal = useMemo(() => budget.fixed_expenses.reduce((sum, item) => sum + item.planned_cents, 0), [budget.fixed_expenses])
  const plannedRemainder = (toCents(income) || 0) - fixedTotal - (toCents(investment) || 0)

  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setNotice('')
    api<Budget>(`/api/budget?period=${period}`).then((data) => {
      if (!active) return
      setBudget(data); setIncome(fromCents(data.fixed_income_cents)); setInvestment(fromCents(data.planned_investment_cents))
    }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'Não foi possível carregar o orçamento.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [period])

  function addExpense(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setNotice('')
    const cents = toCents(draftAmount)
    const name = draftName.trim()
    if (!name || cents === null) { setError('Informe um nome e um valor válido em reais.'); return }
    if (budget.fixed_expenses.some((item) => item.name.toLocaleLowerCase() === name.toLocaleLowerCase())) { setError('Já existe uma despesa fixa com esse nome neste mês.'); return }
    setBudget((current) => ({ ...current, fixed_expenses: [...current.fixed_expenses, { name, planned_cents: cents }] }))
    setDraftName(''); setDraftAmount('')
  }

  async function save() {
    setSaving(true); setError(''); setNotice('')
    const fixedIncome = toCents(income); const plannedInvestment = toCents(investment)
    if (fixedIncome === null || plannedInvestment === null) { setError('Informe valores válidos em reais.'); setSaving(false); return }
    try {
      const data = await api<Budget>(`/api/budget?period=${period}`, { method: 'PUT', body: JSON.stringify({ fixed_income_cents: fixedIncome, fixed_expenses: budget.fixed_expenses.map(({ name, planned_cents }) => ({ name, planned_cents })), planned_investment_cents: plannedInvestment }) })
      setBudget(data); setNotice('Orçamento salvo para este mês.')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Não foi possível salvar o orçamento.') }
    finally { setSaving(false) }
  }

  const display = (cents: number) => hiddenValues ? '••••••' : money(cents)
  return <div className="page-content planning-page">
    <div className="ledger-heading"><div><p className="eyebrow">PLANEJAMENTO FINANCEIRO</p><h1>Orçamento mensal</h1><p className="muted">Planeje sua renda fixa, contas e investimentos por mês.</p></div><label className="month-field"><span>PERÍODO</span><input aria-label="Mês do orçamento" type="month" value={period} onChange={(event) => setPeriod(event.target.value)} /></label></div>
    {error && <div className="ledger-error" role="alert">{error}</div>}{notice && <p className="planning-notice" role="status">{notice}</p>}
    {loading ? <div className="planning-card" role="status">Carregando orçamento…</div> : <>
      <section className="ledger-summary budget-summary" aria-label="Resumo planejado"><article><span>Receita fixa</span><strong>{hiddenValues ? '••••••' : money(toCents(income) || 0)}</strong></article><article><span>Despesas fixas</span><strong>{display(fixedTotal)}</strong></article><article><span>Investimento planejado</span><strong>{hiddenValues ? '••••••' : money(toCents(investment) || 0)}</strong></article><article><span>Sobra planejada</span><strong className={plannedRemainder < 0 ? 'negative-text' : 'positive-text'}>{hiddenValues ? '••••••' : money(plannedRemainder)}</strong></article></section>
      <section className="planning-card"><div className="card-heading"><div><span className="section-caption">PLANEJAMENTO DO MÊS</span><h3>Receita e destinações</h3></div></div><div className="budget-input-grid"><label>Receita fixa planejada (R$)<input inputMode="decimal" value={income} onChange={(event) => setIncome(event.target.value)} placeholder="0,00" /></label><label>Investimento planejado (R$)<input inputMode="decimal" value={investment} onChange={(event) => setInvestment(event.target.value)} placeholder="0,00" /></label></div>
        <div className="budget-expenses-head"><div><span className="section-caption">DESPESAS FIXAS</span><p>O percentual é calculado sobre a receita fixa.</p></div></div>
        {budget.fixed_expenses.length ? <div className="budget-items">{budget.fixed_expenses.map((item, index) => <div className="budget-item" key={`${item.id ?? item.name}-${index}`}><strong>{item.name}</strong><span>{hiddenValues ? '••••••' : money(item.planned_cents)}</span><small>{toCents(income) ? `${((item.planned_cents / (toCents(income) || 1)) * 100).toFixed(1).replace('.', ',')}% da renda` : '— da renda'}</small><button type="button" className="icon-button delete-entry" aria-label={`Remover ${item.name}`} onClick={() => setBudget((current) => ({ ...current, fixed_expenses: current.fixed_expenses.filter((_, itemIndex) => itemIndex !== index) }))}><Trash2 size={15} /></button></div>)}</div> : <p className="planning-empty">Nenhuma despesa fixa cadastrada neste mês.</p>}
        <form className="budget-add-form" onSubmit={addExpense}><label>Descrição<input value={draftName} onChange={(event) => setDraftName(event.target.value)} maxLength={140} placeholder="Ex.: Moradia" /></label><label>Valor mensal (R$)<input inputMode="decimal" value={draftAmount} onChange={(event) => setDraftAmount(event.target.value)} placeholder="0,00" /></label><button className="secondary-button" type="submit"><Plus size={16} />Adicionar despesa</button></form>
        <div className="budget-footer"><p>Saldo planejado = receita fixa − despesas fixas − investimento planejado.</p><button className="primary-button" onClick={save} disabled={saving}><Save size={16} />{saving ? 'Salvando…' : 'Salvar orçamento'}</button></div>
      </section>
    </>}
  </div>
}
