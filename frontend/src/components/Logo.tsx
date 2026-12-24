/** Navya Health Insurance mark: a protective shield holding a heart with a pulse line. */
export function LogoMark({ className = 'size-9' }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" className={className} role="img" aria-label="Navya Health Insurance">
      <defs>
        <linearGradient id="navya-shield" x1="8" y1="4" x2="40" y2="44" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#14b8a6" />
          <stop offset="1" stopColor="#0f5f73" />
        </linearGradient>
      </defs>
      <path d="M24 3 41 9v13c0 11.2-7.2 19.6-17 23C14.2 41.6 7 33.2 7 22V9l17-6Z" fill="url(#navya-shield)" />
      <path d="M24 34.5s-9.5-5.6-9.5-12.1a5.4 5.4 0 0 1 9.5-3.5 5.4 5.4 0 0 1 9.5 3.5c0 6.5-9.5 12.1-9.5 12.1Z" fill="#fff" />
      <path d="M15.5 24h5l1.8-3.6 3 7.2 1.9-3.6h5.3" fill="none" stroke="#f59e0b" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Wordmark({ dark = true, sub }: { dark?: boolean; sub?: string }) {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      <div className="leading-tight">
        <div className={`text-[15px] font-semibold tracking-tight ${dark ? 'text-white' : 'text-slate-900'}`}>Navya <span className="font-normal text-teal-300/90">Health Insurance</span></div>
        {sub && <div className={`text-[11px] ${dark ? 'text-slate-400' : 'text-slate-500'}`}>{sub}</div>}
      </div>
    </div>
  )
}
