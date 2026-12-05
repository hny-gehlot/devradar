import { useEffect, useState } from 'react'
import './App.css'

const pages = ['Overview', 'Explore', 'Opportunities', 'Forecasts', 'Watchlist']
const descriptions = {Overview:'Your window into the evolving developer ecosystem.', Explore:'Discover repositories and technologies.', Opportunities:'Find open-source issues suited to your skills.', Forecasts:'Explore future ecosystem trends.', Watchlist:'Keep track of your favourite repositories.'}
export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('devradar-theme') || 'system')
  const [page, setPage] = useState('Overview')
  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const apply = () => { document.documentElement.dataset.theme = theme === 'system' ? (media.matches ? 'dark' : 'light') : theme }
    apply(); localStorage.setItem('devradar-theme', theme)
    media.addEventListener('change', apply)
    return () => media.removeEventListener('change', apply)
  }, [theme])
  return <div className="shell">
    <aside className="glass sidebar">
      <div className="brand"><svg viewBox="0 0 40 40" width="36" aria-hidden="true"><g fill="none" stroke="currentColor"><circle cx="20" cy="20" r="17"/><circle cx="20" cy="20" r="10"/><path d="M20 20L32 8" strokeWidth="2"/></g><circle cx="20" cy="20" r="2" fill="currentColor"/></svg>devradar.</div>
      <div className="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">{pages.map(p => <button key={p} className={page===p?'active':''} aria-current={page===p?'page':undefined} onClick={()=>setPage(p)}>{p}</button>)}</nav>
      <div className="appearance"><label htmlFor="theme">Appearance</label><select id="theme" value={theme} onChange={e=>setTheme(e.target.value)}><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></div>
    </aside>
    <main><header><span className="eyebrow">DEVELOPER INTELLIGENCE / {page.toUpperCase()}</span><span className="status">Data not connected</span></header>
      <section className="hero"><h1>{page==='Overview'?"See what's next.":page}</h1><p>{descriptions[page]}</p></section>
      {page==='Overview'?<><section className="metrics" aria-label="Metrics">{['Repositories tracked','Open opportunities','Emerging ecosystems'].map(label=><article className="glass metric" key={label}><p>{label}</p><strong>—</strong><small>Awaiting data</small></article>)}</section><section className="glass panel"><h2>Ecosystem momentum</h2><p>Repository activity and future projections</p><div className="empty">Connect GitHub to begin collecting activity.</div></section><section className="glass panel"><h2>On your radar</h2><p>Personalised open-source opportunities</p><div className="empty">Recommendations will appear after data integration.</div></section></>:<section className="glass panel"><h2>{page}</h2><div className="empty">This module is not connected yet.</div></section>}
    </main>
  </div>
}
