import { useEffect, useMemo, useState } from 'react'
import { ArrowDownLeft, ArrowLeftRight, ArrowUpRight, FileUp, RefreshCw, Trash2 } from 'lucide-react'
import { api } from '@/lib/api'

type Kind = 'Receita' | 'Despesa' | 'Transferência'
type Account = { id: number; name: string; archived: boolean }
type Category = { id: number; name: string; kind: 'Receita' | 'Despesa' }
type PreviewRow = {
  row_id: number; import_key: string; entry_date: string; amount_cents: number; description: string; kind: Kind
  external_id: boolean; suggested_category_id: number | null; matched_rule: string | null; duplicate: boolean
  selected: boolean; category_id: number | null; destination_account_id: number | null; learn_rule: boolean
}
type Rule = { id: number; phrase: string; kind: string; category_id: number; category_name: string }
type Preview = { digest: string; filename: string; account_id: number; rows: Omit<PreviewRow, 'selected' | 'category_id' | 'destination_account_id' | 'learn_rule'>[]; duplicates: number; rules_applied: number; ignored_rows: number }
const MAX_CONFIRM_ROWS = 1000
export function ImportPage({ hiddenValues }: { hiddenValues: boolean }) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [rules, setRules] = useState<Rule[]>([])
  const [accountId, setAccountId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [rows, setRows] = useState<PreviewRow[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const selectedCount = useMemo(() => rows.filter((row) => row.selected).length, [rows])

  async function refreshRules() { setRules(await api<Rule[]>('/api/imports/rules')) }
  useEffect(() => {
    let active = true
    Promise.all([api<Account[]>('/api/accounts'), api<Category[]>('/api/categories'), api<Rule[]>('/api/imports/rules')])
      .then(([accountData, categoryData, ruleData]) => {
        if (!active) return
        setAccounts(accountData.filter((account) => !account.archived)); setCategories(categoryData); setRules(ruleData)
        if (accountData.filter((account) => !account.archived)[0]) setAccountId(String(accountData.filter((account) => !account.archived)[0].id))
      }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'Não foi possível preparar a importação.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function inspectFile() {
    setError(''); setNotice(''); setPreview(null); setRows([])
    if (!file) { setError('Selecione um arquivo OFX, QFX, CSV ou PDF.'); return }
    if (!accountId) { setError('Escolha a conta em que o extrato será registrado.'); return }
    if (file.size > 5 * 1024 * 1024) { setError('O limite do arquivo é 5 MB.'); return }
    setBusy(true)
    try {
      const data = await api<Preview>(`/api/imports/preview?account_id=${accountId}&filename=${encodeURIComponent(file.name)}`, { method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' } })
      setPreview(data)
      let selectedByDefault = 0
      setRows(data.rows.map((row) => {
        const selected = !row.duplicate && selectedByDefault < MAX_CONFIRM_ROWS
        if (selected) selectedByDefault += 1
        return { ...row, selected, category_id: row.suggested_category_id, destination_account_id: null, learn_rule: false }
      }))
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Não foi possível ler o arquivo.') }
    finally { setBusy(false) }
  }

  function updateRow(rowId: number, changes: Partial<PreviewRow>) {
    setRows((current) => current.map((row) => row.row_id === rowId ? { ...row, ...changes } : row))
  }

  async function confirmImport() {
    if (!preview || selectedCount === 0) { setError('Marque ao menos uma transação válida para importar.'); return }
    setBusy(true); setError(''); setNotice('')
    try {
      const selected = rows.filter((row) => row.selected)
      const result = await api<{ imported: number; duplicates_skipped: number; rules_created: number }>('/api/imports/confirm', {
        method: 'POST',
        body: JSON.stringify({
          digest: preview.digest,
          account_id: preview.account_id,
          entries: selected.map(({ row_id, import_key, entry_date, amount_cents, description, kind, category_id, destination_account_id, suggested_category_id, learn_rule, duplicate }) => ({ row_id, import_key, entry_date, amount_cents, description, kind, category_id, destination_account_id, suggested_category_id, learn_rule, include_duplicate: duplicate })),
        }),
      })
      const duplicateOverrides = selected.filter((row) => row.duplicate).length
      const skippedDuplicates = Math.max(0, preview.duplicates - duplicateOverrides) + result.duplicates_skipped
      setNotice(`${result.imported} lançamento(s) importado(s). ${skippedDuplicates} duplicado(s) ignorado(s). ${result.rules_created} regra(s) aprendida(s).`)
      setPreview(null); setRows([]); setFile(null)
      await refreshRules()
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Não foi possível confirmar a importação.') }
    finally { setBusy(false) }
  }

  async function removeRule(ruleId: number) {
    setError(''); setNotice('')
    try { await api(`/api/imports/rules/${ruleId}`, { method: 'DELETE' }); await refreshRules(); setNotice('Regra removida.') }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Não foi possível remover a regra.') }
  }

  const availableAccounts = accounts.filter((account) => !account.archived)
  return <div className="page-content import-page">
    <div className="ledger-heading"><div><p className="eyebrow">IMPORTAÇÃO SEGURA</p><h1>Importar extrato</h1><p className="muted">Leia OFX, QFX, CSV ou PDF, revise cada linha e confirme antes de gravar.</p></div></div>
    {error && <div className="ledger-error" role="alert">{error}</div>}{notice && <p className="planning-notice" role="status">{notice}</p>}
    <section className="planning-card import-upload-card"><div className="card-heading"><div><span className="section-caption">1 · SELECIONE A ORIGEM</span><h3>Arquivo e conta</h3></div><FileUp size={18} /></div>
      {loading ? <p className="settings-empty" role="status">Carregando contas e categorias…</p> : <div className="import-source-grid"><label>Conta do extrato<select value={accountId} onChange={(event) => { setAccountId(event.target.value); setPreview(null); setRows([]) }}><option value="">Selecione a conta</option>{availableAccounts.map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}</select></label><label>Arquivo OFX, QFX, CSV ou PDF<input type="file" accept=".ofx,.qfx,.csv,.pdf,text/csv,application/x-ofx,application/pdf" onChange={(event) => { setFile(event.target.files?.[0] || null); setPreview(null); setRows([]); setError('') }} /></label><button className="primary-button" onClick={inspectFile} disabled={busy || !availableAccounts.length}><RefreshCw size={15} />{busy && !preview ? 'Lendo…' : 'Gerar prévia'}</button></div>}
      {!availableAccounts.length && !loading && <div className="ledger-empty compact"><p>Cadastre uma conta antes de importar um extrato.</p></div>}
      <p className="import-privacy-note">O arquivo é processado localmente e não é enviado a um provedor de IA. A extração de PDF é aproximada; confira todas as linhas na prévia. PDF escaneado por imagem ainda não tem OCR.</p>
    </section>
    {preview && <section className="planning-card import-review-card"><div className="card-heading"><div><span className="section-caption">2 · REVISE ANTES DE GRAVAR</span><h3>{preview.filename}</h3><p className="import-counts">{rows.length} linhas válidas · {selectedCount} selecionadas · {preview.duplicates} duplicadas prováveis · {preview.rules_applied} classificadas por regra</p>{preview.ignored_rows > 0 && <p className="import-limit-note">{preview.ignored_rows} linha(s) com data ou valor inválido foram ignoradas; confira o arquivo original.</p>}{rows.filter((row) => !row.duplicate).length > MAX_CONFIRM_ROWS && <p className="import-limit-note">Cada confirmação aceita até 1.000 linhas. As demais ficaram desmarcadas; confirme este lote e gere outra prévia para continuar.</p>}</div></div>
      {!rows.length ? <div className="ledger-empty compact"><p>O arquivo não trouxe linhas para revisar.</p></div> : <div className="import-rows">{rows.map((row) => <article className={`import-row ${row.duplicate ? 'import-row-duplicate' : ''}`} key={row.row_id}>
        <label className="import-select"><input type="checkbox" aria-label={`Incluir linha ${row.row_id}`} checked={row.selected} disabled={!row.selected && selectedCount >= MAX_CONFIRM_ROWS} onChange={(event) => { if (event.target.checked && selectedCount >= MAX_CONFIRM_ROWS) { setError('Cada confirmação aceita até 1.000 linhas.'); return } updateRow(row.row_id, { selected: event.target.checked }); setError('') }} /><span>{row.row_id}</span></label>
        <label>Data<input type="date" value={row.entry_date} onChange={(event) => updateRow(row.row_id, { entry_date: event.target.value })} /></label>
        <label className="import-description">Descrição<input value={row.description} maxLength={250} onChange={(event) => updateRow(row.row_id, { description: event.target.value })} /><small>{row.matched_rule ? `Regra aplicada: ${row.matched_rule}` : row.duplicate ? 'Chave de extrato já encontrada.' : 'Revise a descrição antes de confirmar.'}</small></label>
        <label>Tipo<select value={row.kind} onChange={(event) => { const kind = event.target.value as Kind; updateRow(row.row_id, { kind, category_id: null, destination_account_id: null }) }}><option>Despesa</option><option>Receita</option><option>Transferência</option></select></label>
        <label>Valor (R$)<input type={hiddenValues ? 'password' : 'text'} inputMode="decimal" value={(row.amount_cents / 100).toFixed(2).replace('.', ',')} onChange={(event) => { const digits = event.target.value.replace(/\D/g, ''); updateRow(row.row_id, { amount_cents: Number(digits || 0) }) }} /></label>
        {row.kind === 'Transferência' ? <label>Conta de destino<select value={row.destination_account_id || ''} onChange={(event) => updateRow(row.row_id, { destination_account_id: Number(event.target.value) || null })}><option value="">Selecione</option>{availableAccounts.filter((account) => account.id !== Number(accountId)).map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}</select></label> : <label>Categoria<select value={row.category_id || ''} onChange={(event) => { const categoryId = Number(event.target.value) || null; updateRow(row.row_id, { category_id: categoryId, learn_rule: categoryId !== row.suggested_category_id }) }}><option value="">Selecione</option>{categories.filter((category) => category.kind === row.kind).map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>}
        {row.kind !== 'Transferência' && <label className="import-rule-check"><input type="checkbox" checked={row.learn_rule} onChange={(event) => updateRow(row.row_id, { learn_rule: event.target.checked })} /><span>Aprender regra para descrições parecidas</span></label>}
        {row.duplicate && <p className="import-duplicate-note">Duplicada provável. Se o lançamento for legítimo e distinto, marque para importar mesmo assim.</p>}
        <div className={`import-kind-mark ${row.kind === 'Receita' ? 'income' : row.kind === 'Despesa' ? 'expense' : 'transfer'}`}>{row.kind === 'Receita' ? <ArrowDownLeft size={16} /> : row.kind === 'Despesa' ? <ArrowUpRight size={16} /> : <ArrowLeftRight size={16} />}</div>
      </article>)}</div>}
      <div className="budget-footer"><p>Itens marcados serão gravados como realizados e alterarão os saldos das contas.</p><button className="primary-button" onClick={confirmImport} disabled={busy || selectedCount === 0}>{busy ? 'Confirmando…' : `Confirmar ${selectedCount} lançamento(s)`}</button></div>
    </section>}
    <section className="planning-card import-rules-card"><div className="card-heading"><div><span className="section-caption">CLASSIFICAÇÃO LOCAL</span><h3>Regras aprendidas</h3></div></div>{rules.length ? <div className="import-rules-list">{rules.map((rule) => <div className="settings-row" key={rule.id}><div><strong>“{rule.phrase}”</strong><small>{rule.kind} · {rule.category_name}</small></div><button className="icon-button delete-entry" aria-label={`Remover regra ${rule.phrase}`} onClick={() => removeRule(rule.id)}><Trash2 size={15} /></button></div>)}</div> : <p className="settings-empty">Nenhuma regra aprendida. Marque “Aprender regra” em uma linha para criar a primeira.</p>}</section>
  </div>
}
