import { useEffect, useState, type FormEvent } from 'react'
import { Archive, Plus, WalletCards } from 'lucide-react'
import { api } from '@/lib/api'
import { ThemePicker } from '@/features/theme/ThemePicker'
import type { ThemeMode } from '@/lib/theme'

type Account = { id: number; name: string; balance_cents: number; opening_balance_cents: number; archived: boolean }
type Category = { id: number; name: string; kind: string; color: string }
function brl(cents: number) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(cents / 100) }
function centsFromBRL(raw: string) {
  const clean = raw.trim().replace(/\./g, '').replace(',', '.')
  if (!/^\d*(\.\d{0,2})?$/.test(clean)) return null
  const [whole = '0', fraction = ''] = clean.split('.')
  const value = Number(whole) * 100 + Number((fraction + '00').slice(0, 2))
  return Number.isSafeInteger(value) ? value : null
}

export function AccountsPage({ themeMode, onThemeChange, themeError }: { themeMode: ThemeMode; onThemeChange: (mode: ThemeMode) => Promise<void>; themeError: string }) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [accountName, setAccountName] = useState('')
  const [openingBalance, setOpeningBalance] = useState('')
  const [categoryName, setCategoryName] = useState('')
  const [categoryKind, setCategoryKind] = useState<'Despesa' | 'Receita'>('Despesa')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function refresh() {
    const [accountData, categoryData] = await Promise.all([api<Account[]>('/api/accounts'), api<Category[]>('/api/categories')])
    setAccounts(accountData)
    setCategories(categoryData)
  }
  useEffect(() => { refresh().catch((e) => setError(e.message)) }, [])

  async function addAccount(event: FormEvent) {
    event.preventDefault(); setError('')
    const balance = openingBalance.trim() ? centsFromBRL(openingBalance) : 0
    if (balance === null) { setError('Informe um saldo inicial válido.'); return }
    setBusy(true)
    try {
      await api('/api/accounts', { method: 'POST', body: JSON.stringify({ name: accountName, opening_balance_cents: balance }) })
      setAccountName(''); setOpeningBalance(''); await refresh()
    } catch (e) { setError(e instanceof Error ? e.message : 'Não foi possível adicionar a conta.') }
    finally { setBusy(false) }
  }

  async function addCategory(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      await api('/api/categories', { method: 'POST', body: JSON.stringify({ name: categoryName, kind: categoryKind }) })
      setCategoryName(''); await refresh()
    } catch (e) { setError(e instanceof Error ? e.message : 'Não foi possível adicionar a categoria.') }
    finally { setBusy(false) }
  }

  async function toggleArchive(account: Account) {
    try { await api(`/api/accounts/${account.id}`, { method: 'PATCH', body: JSON.stringify({ archived: !account.archived }) }); await refresh() }
    catch (e) { setError(e instanceof Error ? e.message : 'Não foi possível atualizar a conta.') }
  }

  return <div className="page-content settings-page">
    <div className="ledger-heading"><div><p className="eyebrow">CONFIGURAÇÕES DO ESPAÇO</p><h1>Contas e categorias</h1><p className="muted">Organize onde seu dinheiro fica e como classificar seus lançamentos.</p></div></div>
    {error && <p className="ledger-error" role="alert">{error}</p>}
    <section className="ledger-card settings-card theme-settings-card" aria-labelledby="theme-heading">
      <div className="theme-settings-copy"><span className="section-caption">APARÊNCIA</span><h2 id="theme-heading">Tema do aplicativo</h2><p>Escolha uma aparência fixa ou acompanhe o tema do seu dispositivo.</p></div>
      <ThemePicker value={themeMode} onChange={onThemeChange} />
      {themeError && <p className="theme-save-error" role="status" aria-live="polite">Não foi possível sincronizar a preferência: {themeError}</p>}
    </section>
    <div className="settings-grid">
      <section className="ledger-card settings-card"><div className="card-heading"><div><span className="section-caption">SUAS CONTAS</span><h3>Contas e carteiras</h3></div><div className="summary-icon lavender"><WalletCards size={18} /></div></div>
        <form className="settings-form" onSubmit={addAccount}><label>Nome da conta<input value={accountName} onChange={(e) => setAccountName(e.target.value)} maxLength={120} required placeholder="Ex.: Conta corrente" /></label><label>Saldo inicial<input value={openingBalance} onChange={(e) => setOpeningBalance(e.target.value)} inputMode="decimal" placeholder="0,00" /></label><button className="primary-button" disabled={busy}><Plus size={15} />Adicionar conta</button></form>
        <div className="settings-list">{accounts.map((account) => <div className={`settings-row ${account.archived ? 'archived' : ''}`} key={account.id}><div><strong>{account.name}</strong><small>{account.archived ? 'Arquivada' : 'Ativa'}</small></div><span>{brl(account.balance_cents)}</span><button className="icon-button" onClick={() => toggleArchive(account)} aria-label={account.archived ? 'Reativar conta' : 'Arquivar conta'} title={account.archived ? 'Reativar' : 'Arquivar'}><Archive size={15} /></button></div>)}{!accounts.length && <p className="settings-empty">Nenhuma conta cadastrada.</p>}</div>
      </section>
      <section className="ledger-card settings-card"><div className="card-heading"><div><span className="section-caption">ORGANIZAÇÃO</span><h3>Categorias</h3></div><div className="summary-icon mint"><Plus size={18} /></div></div>
        <form className="settings-form category-form" onSubmit={addCategory}><label>Nome da categoria<input value={categoryName} onChange={(e) => setCategoryName(e.target.value)} maxLength={120} required placeholder="Ex.: Moradia" /></label><label>Tipo<select value={categoryKind} onChange={(e) => setCategoryKind(e.target.value as 'Receita' | 'Despesa')}><option value="Despesa">Despesa</option><option value="Receita">Receita</option></select></label><button className="primary-button" disabled={busy}><Plus size={15} />Adicionar categoria</button></form>
        <div className="category-groups">{(['Despesa', 'Receita'] as const).map((kind) => <div key={kind}><span className="section-caption">{kind === 'Despesa' ? 'DESPESAS' : 'RECEITAS'}</span><div className="category-chips">{categories.filter((category) => category.kind === kind).map((category) => <span key={category.id} className="category-chip" style={{ borderColor: `${category.color}44` }}><i style={{ background: category.color }} />{category.name}</span>)}{!categories.some((category) => category.kind === kind) && <small className="settings-empty">Sem categorias.</small>}</div></div>)}</div>
      </section>
    </div>
    <p className="settings-note">Arquivar uma conta mantém o histórico e impede novos lançamentos nela.</p>
  </div>
}
