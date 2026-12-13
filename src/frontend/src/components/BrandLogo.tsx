import { useEffect, useState, type CSSProperties } from 'react'

type BrandLogoProps = {
  size?: number
  wordmark?: boolean
  layout?: 'horizontal' | 'vertical'
  className?: string
  decorative?: boolean
}

export function BrandLogo({ size = 64, wordmark = false, layout = 'horizontal', className = '', decorative = false }: BrandLogoProps) {
  return <span
    className={`brand-lockup ${wordmark ? `brand-lockup-${layout}` : ''} ${className}`.trim()}
    {...(decorative ? { 'aria-hidden': true } : { role: 'img', 'aria-label': 'Salom Finance' })}
    style={{ '--brand-size': `${size}px` } as CSSProperties}
  >
    <svg className="brand-logo" viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <rect className="brand-logo-bg" width="64" height="64" rx="17" />
      <g className="brand-logo-orbit" fill="none" strokeWidth="5" strokeLinecap="round">
        <g className="brand-logo-arc-group">
          <path className="brand-logo-arc" pathLength="1" d="M43 20C40.5 16 36.5 14 32 14C25 14 20 17.5 20 22.5C20 26 21.5 28 24.5 29.5L27.5 30.5" />
        </g>
        <g className="brand-logo-arc-group" transform="rotate(180 32 32)">
          <path className="brand-logo-arc" pathLength="1" d="M43 20C40.5 16 36.5 14 32 14C25 14 20 17.5 20 22.5C20 26 21.5 28 24.5 29.5L27.5 30.5" />
        </g>
      </g>
      <circle className="brand-logo-core" cx="32" cy="32" r="4" />
    </svg>
    {wordmark && <span className="brand-wordmark" aria-hidden="true"><b>Salom</b><small>FINANCE</small></span>}
  </span>
}

export function OpeningSplash() {
  return <main className="brand-splash brand-splash-opening">
    <div className="brand-splash-content">
      <BrandLogo size={96} wordmark layout="vertical" className="brand-opening-lockup" />
    </div>
  </main>
}

export function LoadingScreen({ delayed = false }: { delayed?: boolean }) {
  const [visible, setVisible] = useState(!delayed)
  useEffect(() => {
    if (!delayed) return
    const timer = window.setTimeout(() => setVisible(true), 300)
    return () => window.clearTimeout(timer)
  }, [delayed])

  if (!visible) return <div className="loading-screen loading-screen-pending" aria-hidden="true" />
  return <main className="brand-splash" role="status" aria-live="polite">
    <div className="brand-splash-content">
      <BrandLogo size={64} wordmark layout="vertical" className="brand-loading-lockup" />
      <span className="brand-splash-message">Carregando seu espaço...</span>
    </div>
  </main>
}
