import type { FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

type Props = { registering: boolean; setRegistering: (value: boolean) => void; onSubmit: (event: FormEvent<HTMLFormElement>) => void; error: string }

export function AuthScreen({ registering, setRegistering, onSubmit, error }: Props) {
  return <main className="auth-page">
    <section className="auth-card" aria-labelledby="auth-title">
      <div className="brand-mark" aria-hidden="true">S</div>
      <p className="eyebrow">FINANÇAS NO SEU RITMO</p>
      <h1 id="auth-title">Seu dinheiro, com mais clareza.</h1>
      <p className="auth-copy">Um espaço privado para acompanhar o que entra, o que sai e os planos que importam.</p>
      <form className="auth-form" onSubmit={onSubmit}>
        <Label htmlFor="email">E-mail</Label>
        <Input id="email" name="email" type="email" autoComplete="email" maxLength={254} required />
        <Label htmlFor="password">Senha</Label>
        <Input id="password" name="password" type="password" autoComplete={registering ? 'new-password' : 'current-password'} minLength={12} maxLength={256} required />
        {registering && <span className="field-hint">Use ao menos 12 caracteres.</span>}
        {error && <p className="form-error" role="alert">{error}</p>}
        <Button className="primary-button" type="submit">{registering ? 'Criar espaço privado' : 'Entrar'}</Button>
      </form>
      <button className="text-button" type="button" onClick={() => setRegistering(!registering)}>
        {registering ? 'Já tenho cadastro · Entrar' : 'Primeiro acesso · Criar conta'}
      </button>
      <p className="privacy-note">Seus dados ficam armazenados neste computador.</p>
    </section>
    <aside className="auth-aside" aria-label="Sobre o Salom Finance">
      <div className="orb orb-one" /><div className="orb orb-two" />
      <span className="aside-tag">SALOM FINANCE · LOCAL</span>
      <blockquote>“Cuidar do presente ajuda a construir o que vem depois.”</blockquote>
      <div className="aside-footer"><span>Clareza para hoje.</span><span>Planos para amanhã.</span></div>
    </aside>
  </main>
}
