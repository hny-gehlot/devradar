import { Analytics } from '@vercel/analytics/react'
import { useEffect, useRef, useState } from 'react'
import './App.css'
import { PageIcon, CommandPalette } from './Navigation.jsx'
import ResponseInsights from './ResponseInsights.jsx'
import Recommendations from './Recommendations.jsx'
import RepositoryHealth from './RepositoryHealth.jsx'
import Watchlist from './Watchlist.jsx'
import Forecasts from './Forecasts.jsx'
import { normalizeRepository, parseWatchlist, toggleRepository, WATCHLIST_KEY, WATCHLIST_LIMIT } from './watchlist.mjs'

const pages = ['Overview', 'Explore', 'Opportunities', 'Recommendations', 'Response insights', 'Repository health', 'Forecasts', 'Watchlist']
const descriptions = {Overview:'Your window into the evolving developer ecosystem.', Explore:'Discover repositories and technologies.', Opportunities:'Find open-source issues suited to your skills.', Recommendations:'Find live issues that match your technical interests.', 'Response insights':'Explore the experimental model for new issue responses.', 'Repository health':'Inspect public repository maintenance and activity signals.', Forecasts:'Explore experimental Python package download forecasts.', Watchlist:'Keep track of your favourite repositories.'}
const languages = ['Python', 'JavaScript', 'TypeScript', 'Java', 'Go', 'Rust', 'All']
const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const empty = {items: [], fetched_at: null, incomplete: false}
function formatTotal(result) {
  if (!Number.isSafeInteger(result.total_count) || result.total_count < 0) {
    return '—'
  }

  return result.total_count.toLocaleString()
}

async function fetchData(path, signal) {
  const response = await fetch(`${API}/api/${path}`, {signal})
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`)
  }
  return response.json()
}

function RepoList({items, watchlist, onToggle}) {
  return items.length ? <div className="results">{items.map(r => <article className="result" key={r.id}><div><a href={r.url} target="_blank" rel="noreferrer">{r.name} ↗</a><p>{r.description || 'No description provided.'}</p><small>{r.language || 'Language unspecified'}</small></div><div className="watch-actions"><span className="stat">★ {r.stars.toLocaleString()}</span><button type="button" className="watch-button" aria-pressed={watchlist.includes(normalizeRepository(r.name))} aria-label={`${watchlist.includes(normalizeRepository(r.name)) ? 'Remove' : 'Save'} ${r.name} ${watchlist.includes(normalizeRepository(r.name)) ? 'from' : 'to'} watchlist`} onClick={()=>onToggle(r.name)}>{watchlist.includes(normalizeRepository(r.name))?'★ Saved':'☆ Save'}</button></div></article>)}</div> : <div className="empty">No repositories found.</div>
}
function IssueList({items}) {
  return items.length ? <div className="results">{items.map(r => <article className="result" key={r.id}><div><small>{r.repository}</small><a href={r.url} target="_blank" rel="noreferrer">{r.title} ↗</a><small>Good first issue · Check availability on GitHub</small></div><span className="stat">{r.comments} comments</span></article>)}</div> : <div className="empty">No matching issues found.</div>
}

function PaginatedResults({
  resource,
  initial,
  query,
  watchlist,
  onToggle
}) {
  const [items, setItems] = useState(initial.items)
  const [currentPage, setCurrentPage] = useState(initial.page || 1)
  const [total, setTotal] = useState(initial.total_count)
  const [lastCount, setLastCount] = useState(initial.items.length)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [stale, setStale] = useState(Boolean(initial.stale))
  const [incomplete, setIncomplete] = useState(Boolean(initial.incomplete))

  const requestRef = useRef(null)
  const pageSize = initial.page_size || 20

  useEffect(() => {
    return () => requestRef.current?.abort()
  }, [])

  const hasMore = currentPage < 50 && (
    Number.isSafeInteger(total)
      ? currentPage * pageSize < Math.min(total, 1000)
      : lastCount === pageSize
  )

  async function loadMore() {
    if (requestRef.current || !hasMore) return

    const controller = new AbortController()
    requestRef.current = controller

    setLoadingMore(true)
    setLoadError('')

    try {
      const nextPage = currentPage + 1

      const params = new URLSearchParams({
        language: query.language,
        page: String(nextPage)
      })

      if (resource === 'repositories') {
        params.set('keyword', query.keyword)
      }

      const data = await fetchData(
        `${resource}?${params}`,
        controller.signal
      )

      if (controller.signal.aborted) return

      setItems(previous => {
        const unique = new Map(
          previous.map(item => [item.id, item])
        )

        data.items.forEach(item => {
          unique.set(item.id, item)
        })

        return [...unique.values()]
      })

      setCurrentPage(nextPage)
      setTotal(data.total_count)
      setLastCount(data.items.length)
      setStale(previous => previous || Boolean(data.stale))
      setIncomplete(previous => previous || Boolean(data.incomplete))

    } catch (error) {
      if (!controller.signal.aborted) {
        setLoadError(
          error instanceof TypeError
            ? 'Unable to connect. Please try again.'
            : error.message
        )
      }
    } finally {
      requestRef.current = null

      if (!controller.signal.aborted) {
        setLoadingMore(false)
      }
    }
  }

  return (
    <>
      {resource === 'repositories' ? (
        <RepoList
          items={items}
          watchlist={watchlist}
          onToggle={onToggle}
        />
      ) : (
        <IssueList items={items} />
      )}

      <div className="pagination-footer">
        <p className="data-note" aria-live="polite">
          Showing {items.length.toLocaleString()} unique results
          {Number.isSafeInteger(total)
            ? ` · ${total.toLocaleString()} GitHub matches`
            : ''}
          {' · '}Page {currentPage}
        </p>

        {stale && (
          <p className="data-note">
            Some results may be from older cached data.
          </p>
        )}

        {incomplete && (
          <p className="data-note">
            GitHub reported incomplete search results.
          </p>
        )}

        {loadError && (
          <p className="error" role="alert">
            {loadError}
          </p>
        )}

        {hasMore && (
          <button
            type="button"
            className="action load-more"
            disabled={loadingMore}
            onClick={loadMore}
          >
            {loadingMore ? 'Loading results…' : 'Load more'}
          </button>
        )}

        {!hasMore && currentPage === 50 && (
          <p className="data-note">
            GitHub search limit reached. Refine your search
            to discover more results.
          </p>
        )}
      </div>
    </>
  )
}

export default function App() {
const [theme, setTheme] = useState(() => {
  try {
    const value = localStorage.getItem('devradar-theme')
    return ['light', 'dark'].includes(value) ? value : 'dark'
  } catch {
    return 'dark'
  }
})
  const [page, setPage] = useState('Overview')
  const [menuOpen, setMenuOpen] = useState(false)
  const palette = useRef(null)
  function navigate(next) { setPage(next); setMenuOpen(false); window.scrollTo(0, 0) }
  useEffect(() => {
    function shortcut(e) { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); if (palette.current && !palette.current.open) { palette.current.showModal(); palette.current.querySelector('input')?.focus() } } }
    window.addEventListener('keydown', shortcut)
    return () => window.removeEventListener('keydown', shortcut)
  }, [])
  const [watchlist, setWatchlist] = useState(() => {
    try { return parseWatchlist(localStorage.getItem(WATCHLIST_KEY)) } catch { return [] }
  })
  const [watchNotice, setWatchNotice] = useState('')
  const [healthRepository, setHealthRepository] = useState('pallets/flask')
  function toggleWatch(value) {
    const name = normalizeRepository(value)
    if (!name) { setWatchNotice('Invalid repository name.'); return }
    if (!watchlist.includes(name) && watchlist.length >= WATCHLIST_LIMIT) { setWatchNotice('Watchlist is full. Remove a repository first.'); return }
    const updated = toggleRepository(watchlist, name)
    setWatchlist(updated)
    try {
      localStorage.setItem(WATCHLIST_KEY, JSON.stringify(updated))
      setWatchNotice(updated.includes(name) ? `${name} saved to your watchlist.` : `${name} removed from your watchlist.`)
    } catch { setWatchNotice('Browser storage is unavailable. Changes will not survive a refresh.') }
  }
  function inspectRepository(name) {
    setHealthRepository(name)
    navigate('Repository health')
  }
  const [language, setLanguage] = useState('Python')
  const [keyword, setKeyword] = useState('')
  const [query, setQuery] = useState({language: 'Python', keyword: '', revision: 0})
  const [result, setResult] = useState({key: '', repos: empty, issues: empty, error: ''})
  const key = JSON.stringify([page, query])
  const needsData = ['Overview', 'Explore', 'Opportunities'].includes(page)
  const loading = needsData && result.key !== key
  const repos = loading ? empty : result.repos
  const issues = loading ? empty : result.issues
  const error = loading ? '' : result.error
  useEffect(() => {
  document.documentElement.dataset.theme = theme

  try {
    localStorage.setItem('devradar-theme', theme)
  } catch {
    /* Theme remains active for this session. */
  }
  }, [theme])
  useEffect(() => {
    if (!needsData) return
    const controller = new AbortController()
    let active = true
    const load = async () => {
      let r = empty, i = empty, error = ''
      try {
        if (page !== 'Opportunities') r = await fetchData(`repositories?${new URLSearchParams({language:query.language, keyword:query.keyword})}`, controller.signal)
        if (page !== 'Explore') i = await fetchData(`opportunities?${new URLSearchParams({language:query.language})}`, controller.signal)
      } catch (e) {
        error = e instanceof TypeError
      ? 'DevRadar is temporarily unable to connect to its server. Please try again shortly.'
      : e.message
      }
      if (active) setResult({key, repos:r, issues:i, error})
    }
    load()
    return () => { active = false; controller.abort() }
  }, [page, query, key, needsData])
  const submit = e => { e.preventDefault(); setQuery(q => ({language, keyword:page === 'Opportunities' ? '' : keyword.trim(), revision:q.revision+1})) }
  const fetched = [repos.fetched_at, issues.fetched_at].filter(Boolean).sort().at(-1)
  return <div className="shell">
    <Analytics />
    <a className="skip-link" href="#workspace">Skip to content</a>
    <CommandPalette dialogRef={palette} pages={pages} descriptions={descriptions} onNavigate={navigate}/>
    <aside className={`glass sidebar ${menuOpen ? 'menu-open' : ''}`}>
      <div className="brand"><svg viewBox="0 0 40 40" width="36" aria-hidden="true"><g fill="none" stroke="currentColor"><circle cx="20" cy="20" r="17"/><circle cx="20" cy="20" r="10"/><path d="M20 20L32 8" strokeWidth="2"/></g><circle cx="20" cy="20" r="2" fill="currentColor"/></svg>devradar.</div>
      <button type="button" className="mobile-menu" aria-expanded={menuOpen} aria-controls="workspace-navigation" onClick={()=>setMenuOpen(v=>!v)}><PageIcon name="Menu"/> Menu</button>
      <div className="sidebar-content" id="workspace-navigation">
        <button type="button" className="palette-trigger" onClick={()=>{palette.current?.showModal(); palette.current?.querySelector('input')?.focus()}}><PageIcon name="Search"/><span>Quick navigation</span><kbd>⌘ K</kbd></button>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">{pages.map(p => <button type="button" key={p} className={page===p?'active':''} aria-current={page===p?'page':undefined} onClick={()=>navigate(p)}><PageIcon name={p}/><span>{p}</span>{p==='Watchlist' && watchlist.length>0 && <span className="watch-count">{watchlist.length}</span>}</button>)}</nav>
        <div className="appearance"><span id="theme-label">Appearance</span><div className="theme-switch" role="group" aria-labelledby="theme-label">{[['light','Sun'],['dark','Moon']].map(([value,icon])=><button type="button" key={value} aria-label={`${value} theme`} aria-pressed={theme===value} onClick={()=>setTheme(value)}><PageIcon name={icon}/><span>{value[0].toUpperCase()+value.slice(1)}</span></button>)}</div><small>DevRadar · v1.2</small></div>
      </div>
    </aside>
    <main id="workspace" tabIndex={-1}><header><span className="eyebrow">DEVELOPER INTELLIGENCE / {page.toUpperCase()}</span><span className="status" role="status">{page==='Response insights'?'Experimental model':page==='Recommendations'?'Content-based matching':page==='Repository health'?'GitHub activity indicators':page==='Watchlist'?'Saved on this device':page==='Forecasts'?'Experimental forecasts':!needsData?'Coming later':loading?'Fetching GitHub…':error?'Data unavailable or partial':fetched?'GitHub · '+new Date(fetched).toLocaleString():'Awaiting data'}</span></header>
      <section className="hero"><h1>{page==='Overview'?"See what's next.":page}</h1><p>{descriptions[page]}</p></section>
      {page==='Overview' && <section className="overview-shortcuts" aria-label="Explore DevRadar">{[{page:'Recommendations',title:'Find your next contribution',note:'Match live issues to your skills.'},{page:'Repository health',title:'Inspect a repository',note:'Understand maintenance activity.'},{page:'Forecasts',title:'Explore momentum',note:'See weekly package forecasts.'}].map(item=><button type="button" className="glass shortcut" key={item.page} onClick={()=>navigate(item.page)}><span className="shortcut-icon"><PageIcon name={item.page}/></span><span><strong>{item.title}</strong><small>{item.note}</small></span><PageIcon name="Arrow"/></button>)}</section>}
      {watchNotice && <div className="watch-notice" role="status">{watchNotice}<button type="button" className="watch-button" onClick={()=>setWatchNotice('')} aria-label="Dismiss watchlist message">Dismiss</button></div>}
      {needsData && <><form className="glass filters" onSubmit={submit}><label>Language<select value={language} onChange={e=>setLanguage(e.target.value)}>{languages.map(l=><option key={l}>{l}</option>)}</select></label>{page!=='Opportunities'&&<label>Repository keyword<input value={keyword} onChange={e=>setKeyword(e.target.value)} placeholder="e.g. machine learning" maxLength={60}/></label>}<button className="action" disabled={loading}>Search / refresh</button></form><p className="data-note">Showing {query.language} results · Up to 20 results per page · Cached for up to ten minutes.</p>{error&&<p role="alert" className="glass error">{error}</p>}{(repos.stale || issues.stale) && (
  <p className="data-note" role="status">
    Showing cached results because fresh GitHub data
    is temporarily unavailable.
  </p>
)}
{(repos.incomplete||issues.incomplete)&&<p className="data-note">GitHub reported incomplete results.</p>}</>}
      {page==='Overview'?<><section className="metrics" aria-label="Metrics">{[
  {
    label: 'Matching repositories',
    value: formatTotal(repos),
    note: repos.incomplete
      ? 'Incomplete GitHub search'
      : 'GitHub-reported search total'
  },
  {
    label: 'Matching open issues',
    value: formatTotal(issues),
    note: issues.incomplete
      ? 'Incomplete GitHub search'
      : 'Unassigned good first issues · Language only'
  },
  {
    label: 'Forecasting packages',
    value: '10',
    note: 'Supported Python packages'
  }
  ].map(m=><article className="glass metric" key={m.label}><div className="metric-label"><p>{m.label}</p><PageIcon name={m.label==='Matching repositories'?'Explore':m.label==='Matching open issues'?'Opportunities':'Forecasts'}/></div><strong>{m.value}</strong><small>{m.note}</small></article>)}</section><section className="glass panel"><div className="panel-heading"><h2>Repository discovery</h2><button type="button" className="text-action" onClick={()=>navigate('Explore')}>View all <PageIcon name="Arrow"/></button></div><p>Popular repositories by stars, not growth predictions.</p>{loading?<div className="empty">Loading repositories…</div>:repos.fetched_at?<RepoList items={repos.items.slice(0,5)} watchlist={watchlist} onToggle={toggleWatch}/>:<div className="empty">Repository data unavailable.</div>}</section><section className="glass panel"><div className="panel-heading"><h2>On your radar</h2><button type="button" className="text-action" onClick={()=>navigate('Opportunities')}>View all <PageIcon name="Arrow"/></button></div><p>Recent beginner-labelled issues. Visit Recommendations for skill-based matching.</p>{loading?<div className="empty">Loading issues…</div>:issues.fetched_at?<IssueList items={issues.items.slice(0,5)}/>:<div className="empty">Issue data unavailable.</div>}</section></>:page==='Recommendations'?<Recommendations/>:page==='Response insights'?<ResponseInsights/>:page==='Repository health'?<RepositoryHealth initialRepository={healthRepository} watchlist={watchlist} onToggle={toggleWatch}/>:page==='Forecasts'?<Forecasts/>:page==='Watchlist'?<Watchlist items={watchlist} onToggle={toggleWatch} onInspect={inspectRepository}/>:page==='Explore'||page==='Opportunities'?<section className="glass panel"><h2>{page==='Explore'?'Repositories':'Contribution opportunities'}</h2>{loading?<div className="empty">Loading GitHub data…</div>:page==='Explore'?(repos.fetched_at?<PaginatedResults
  key={key}
  resource="repositories"
  initial={repos}
  query={query}
  watchlist={watchlist}
  onToggle={toggleWatch}
/>:<div className="empty">Repository data unavailable.</div>):(issues.fetched_at?<PaginatedResults
  key={key}
  resource="opportunities"
  initial={issues}
  query={query}
/>:<div className="empty">Issue data unavailable.</div>)}</section>:<section className="glass panel"><h2>{page}</h2><div className="empty">{page==='Forecasts'?'Forecasts require historical training data and evaluation.':'Watchlist storage is not connected yet.'}</div></section>}
    </main>
  </div>
}
