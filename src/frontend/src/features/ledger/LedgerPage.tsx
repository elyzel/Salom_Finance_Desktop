import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { ArrowDownLeft, ArrowUpRight, ArrowLeftRight, CalendarClock, Check, Pencil, Plus, Trash2, WalletCards } from 'lucide-react'
import { api } from '@/lib/api'

type Account = { id: number; name: string; balance_cents: number; archived: boolean }
type Category = { id: number; name: string; kind: 'Receita' | 'Despesa'; color: string }
type Kind = 'Receita' | 'Despesa' | 'Transferência'
type Entry = {
  id: number; kind: Kind; entry_date: string; amount_cents: number; description: string; account_id: number
  account_name: string; category_id: number | null; category_name: string | null; destination_account_id: number | null
  destination_account_name: string | null; scheduled: boolean; installment_number: number | null; installment_total: number | null
}

function dateInputValue(value = new Date()) {
  const local = new Date(value.getTime() - value.getTimezoneOffset() * 60000)
  return local.toISOString().slice(0, 10)
}
function brl(cents: number) {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(cents / 100)
}
function parseCents(raw: string) {
  const clean = raw.trim().replace(/\./g, '').replace(',', '.')
  if (!/^\d+(\.\d{0,2})?$/.test(clean)) return null
  const [whole, fraction = ''] = clean.split('.')
  const result = Number(whole) * 100 + Number((fraction + '00').slice(0, 2))
  return Number.isSafeInteger(result) && result > 0 ? result : null
}
function monthBounds(month: string) {
  const [year, monthNumber] = month.split('-').map(Number)
  const last = new Date(year, monthNumber, 0).getDate()
  return { from: `${month}-01`, to: `${month}-${String(last).padStart(2, '0')}` }
}

export function LedgerPage({ createPulse, onManageAccounts, hiddenValues }: { createPulse: number; onManageAccounts: () => void; hiddenValues: boolean }) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [entries, setEntries] = useState<Entry[]>([])
  const [month, setMonth] = useState(() => dateInputValue().slice(0, 7))
  const [filter, setFilter] = useState<'all' | 'scheduled' | 'posted'>('all')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<Entry | null>(null)
  const [kind, setKind] = useState<Kind>('Despesa')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const lastPulse = useRef(createPulse)
  const bounds = useMemo(() => monthBounds(month), [month])

  async function refresh() {
    const [accountData, categoryData, entryData] = await Promise.all([
      api<Account[]>('/api/accounts'), api<Category[]>('/api/categories'),
      api<Entry[]>(`/api/entries?date_from=${bounds.from}&date_to=${bounds.to}&include_scheduled=true`),
    ])
    setAccounts(accountData)
    setCategories(categoryData)
    setEntries(entryData)
    setError('')
  }

  useEffect(() => { refresh().catch((e) => setError(e.message)) }, [month])
  useEffect(() => {
    if (createPulse !== lastPulse.current) {
      lastPulse.current = createPulse
      startCreate()
    }
  }, [createPulse])

  function startCreate() {
    setEditing(null)
    setKind('Despesa')
    setError('')
    setDialogOpen(true)
  }

  function startEdit(entry: Entry) {
    setEditing(entry)
    setKind(entry.kind)
    setError('')
    setDialogOpen(true)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)
    const form = new FormData(event.currentTarget)
    const amount = parseCents(String(form.get('amount') || ''))
    const accountId = Number(form.get('account_id'))
    const destinationId = kind === 'Transferência' ? Number(form.get('destination_account_id')) : null
    const categoryId = kind === 'Transferência' ? null : Number(form.get('category_id'))
    if (!amount) { setError('Informe um valor válido em reais, por exemplo 125,90.'); setBusy(false); return }
    if (!accountId || (kind === 'Transferência' && !destinationId) || (kind !== 'Transferência' && !categoryId)) {
      setError('Preencha a conta e os campos necessários.'); setBusy(false); return
    }
    const base = {
      entry_date: String(form.get('entry_date')),
      amount_cents: amount,
      description: String(form.get('description') || '').trim(),
      account_id: accountId,
      category_id: categoryId,
      destination_account_id: destinationId,
    }
    try {
      if (editing) {
        await api(`/api/entries/${editing.id}`, { method: 'PATCH', body: JSON.stringify({ ...base, scheduled: form.get('scheduled') === 'on' }) })
      } else {
        await api('/api/entries', { method: 'POST', body: JSON.stringify({ ...base, kind, scheduled: form.get('scheduled') === 'on', installment_count: Number(form.get('installment_count') || 1) }) })
      }
      setDialogOpen(false)
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Não foi possível salvar o lançamento.')
    } finally { setBusy(false) }
  }

  async function remove(entry: Entry) {
    if (!window.confirm(`Excluir “${entry.description}”? O saldo da conta será ajustado.`)) return
    try { await api(`/api/entries/${entry.id}`, { method: 'DELETE' }); await refresh() }
    catch (e) { setError(e instanceof Error ? e.message : 'Não foi possível excluir.') }
  }

  async function realize(entry: Entry) {
    try { await api(`/api/entries/${entry.id}/realize`, { method: 'POST' }); await refresh() }
    catch (e) { setError(e instanceof Error ? e.message : 'Não foi possível confirmar o lançamento.') }
  }

  const availableAccounts = accounts.filter((account) => !account.archived)
  const visibleEntries = entries.filter((entry) => filter === 'all' || (filter === 'scheduled' ? entry.scheduled : !entry.scheduled))
  const totals = entries.reduce((sum, entry) => {
    if (entry.scheduled || entry.kind === 'Transferência') return sum
    if (entry.kind === 'Receita') sum.income += entry.amount_cents
    if (entry.kind === 'Despesa') sum.expenses += entry.amount_cents
    return sum
  }, { income: 0, expenses: 0 })
  const selectedCategories = categories.filter((category) => category.kind === kind)

  return <div className="page-content ledger-page">
    <div className="ledger-heading"><div><p className="eyebrow">MOVIMENTAÇÃO FINANCEIRA</p><h1>Lançamentos</h1><p className="muted">Receitas, despesas, transferências e compromissos futuros.</p></div><div className="ledger-tools"><label className="month-field"><span>PERÍODO</span><input aria-label="Mês dos lançamentos" type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></label><button className="new-entry" onClick={startCreate}><Plus size={16} /><span>Novo lançamento</span></button></div></div>
    <section className="ledger-summary" aria-label="Resumo dos lançamentos"><article><span>Receitas confirmadas</span><strong>{hiddenValues ? '••••••' : brl(totals.income)}</strong></article><article><span>Despesas confirmadas</span><strong>{hiddenValues ? '••••••' : brl(totals.expenses)}</strong></article><article><span>Saldo do período</span><strong>{hiddenValues ? '••••••' : brl(totals.income - totals.expenses)}</strong></article></section>
    <section className="ledger-card"><div className="ledger-card-head"><div className="ledger-tabs" role="tablist" aria-label="Filtrar lançamentos">
      {([['all', 'Todos'], ['posted', 'Realizados'], ['scheduled', 'Agendados']] as const).map(([key, label]) => <button key={key} role="tab" aria-selected={filter === key} className={filter === key ? 'selected' : ''} onClick={() => setFilter(key)}>{label}<span>{key === 'all' ? entries.length : entries.filter((e) => key === 'scheduled' ? e.scheduled : !e.scheduled).length}</span></button>)}
    </div><button className="text-button manage-link" onClick={onManageAccounts}><WalletCards size={15} />Contas e categorias</button></div>
      {error && !dialogOpen && <div className="ledger-error" role="alert">{error}</div>}
      {!availableAccounts.length ? <div className="ledger-empty"><div className="empty-icon"><WalletCards size={22} /></div><h2>Adicione uma conta para começar</h2><p>Cadastre suas contas e categorias antes do primeiro lançamento.</p><button className="primary-button" onClick={onManageAccounts}>Configurar contas e categorias</button></div>
        : visibleEntries.length ? <div className="entry-list">{visibleEntries.map((entry) => <article className={`entry-row ${entry.scheduled ? 'entry-scheduled' : ''}`} key={entry.id}>
          <div className={`entry-kind-icon ${entry.kind === 'Receita' ? 'income' : entry.kind === 'Transferência' ? 'transfer' : 'expense'}`}>{entry.kind === 'Receita' ? <ArrowDownLeft size={18} /> : entry.kind === 'Transferência' ? <ArrowLeftRight size={18} /> : <ArrowUpRight size={18} />}</div>
          <div className="entry-main"><div className="entry-title-line"><strong>{entry.description}</strong>{entry.installment_total && <span className="installment-chip">Parcela {entry.installment_number}/{entry.installment_total}</span>}{entry.scheduled && <span className="scheduled-chip"><CalendarClock size={12} />Agendado</span>}</div><div className="entry-subline"><span>{new Intl.DateTimeFormat('pt-BR').format(new Date(`${entry.entry_date}T12:00:00`))}</span><i />{entry.kind === 'Transferência' ? <span>{entry.account_name} → {entry.destination_account_name}</span> : <span>{entry.category_name || 'Sem categoria'} · {entry.account_name}</span>}</div></div>
          <strong className={`entry-amount ${entry.kind === 'Receita' ? 'positive' : entry.kind === 'Transferência' ? 'neutral' : 'negative'}`}>{hiddenValues ? '••••••' : `${entry.kind === 'Receita' ? '+' : entry.kind === 'Despesa' ? '−' : ''}${brl(entry.amount_cents)}`}</strong>
          <div className="entry-actions">{entry.scheduled && entry.entry_date <= dateInputValue() && <button className="icon-button realize-button" onClick={() => realize(entry)} aria-label="Marcar lançamento como realizado" title="Marcar realizado"><Check size={16} /></button>}<button className="icon-button" onClick={() => startEdit(entry)} aria-label="Editar lançamento" title="Editar"><Pencil size={15} /></button><button className="icon-button delete-entry" onClick={() => remove(entry)} aria-label="Excluir lançamento" title="Excluir"><Trash2 size={15} /></button></div>
        </article>)}</div> : <div className="ledger-empty compact"><p>Nenhum lançamento neste período.</p><button className="text-button" onClick={startCreate}>Adicionar o primeiro lançamento</button></div>}
      <div className="ledger-footnote">Transferências ficam fora dos totais de receitas e despesas. Agendamentos não alteram os saldos atuais.</div>
    </section>

    {dialogOpen && <div className="dialog-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setDialogOpen(false) }}><section className="entry-dialog" role="dialog" aria-modal="true" aria-labelledby="entry-dialog-title">
      <div className="dialog-head"><div><span className="section-caption">{editing ? 'ATUALIZAR REGISTRO' : 'NOVO REGISTRO'}</span><h2 id="entry-dialog-title">{editing ? 'Editar lançamento' : 'Adicionar lançamento'}</h2></div><button className="icon-button" onClick={() => setDialogOpen(false)} aria-label="Fechar">×</button></div>
      {!editing && <div className="kind-switch" role="group" aria-label="Tipo do lançamento">{(['Despesa', 'Receita', 'Transferência'] as const).map((value) => <button key={value} type="button" className={kind === value ? 'active' : ''} onClick={() => setKind(value)}>{value}</button>)}</div>}
      <form className="entry-form" onSubmit={submit}>
        <label className="wide">Descrição<input name="description" defaultValue={editing?.description || ''} autoFocus maxLength={250} required placeholder="Ex.: Conta de luz" /></label>
        <label>Valor<input name="amount" defaultValue={editing ? (editing.amount_cents / 100).toFixed(2).replace('.', ',') : ''} inputMode="decimal" required placeholder="0,00" /></label>
        <label>Data<input name="entry_date" type="date" defaultValue={editing?.entry_date || dateInputValue()} required /></label>
        <label>Conta de origem<select name="account_id" defaultValue={editing?.account_id || ''} required><option value="" disabled>Selecione a conta</option>{availableAccounts.map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}</select></label>
        {kind === 'Transferência' ? <label>Conta de destino<select name="destination_account_id" defaultValue={editing?.destination_account_id || ''} required><option value="" disabled>Selecione a conta</option>{availableAccounts.filter((account) => account.id !== (editing?.account_id || 0)).map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}</select></label> : <label>Categoria<select name="category_id" defaultValue={editing?.category_id || ''} required><option value="" disabled>Selecione a categoria</option>{selectedCategories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>}
        {!editing && <label>Parcelas<select name="installment_count" defaultValue="1">{Array.from({ length: 24 }, (_, i) => i + 1).map((number) => <option key={number} value={number}>{number === 1 ? 'À vista' : `${number} parcelas`}</option>)}</select></label>}
        <label className="check-field wide"><input name="scheduled" type="checkbox" defaultChecked={editing?.scheduled || false} /><span><b>{editing ? 'Manter como agendado' : 'Agendar para depois'}</b><small>O saldo atual não muda enquanto estiver agendado.</small></span></label>
        {error && <p className="form-error wide" role="alert">{error}</p>}
        <div className="dialog-actions wide"><button className="text-button" type="button" onClick={() => setDialogOpen(false)}>Cancelar</button><button className="primary-button" type="submit" disabled={busy}>{busy ? 'Salvando…' : editing ? 'Salvar alterações' : 'Salvar lançamento'}</button></div>
      </form>
    </section></div>}
  </div>
}
