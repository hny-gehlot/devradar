import { useState } from 'react'
import { normalizeRepository, WATCHLIST_LIMIT } from './watchlist.mjs'

export default function Watchlist({ items, onToggle, onInspect }) {
  const [name, setName] = useState('')
  const [message, setMessage] = useState('')

  function add(e) {
    e.preventDefault()
    const repo = normalizeRepository(name)
    if (!repo) { setMessage('Enter a repository as owner/name.'); return }
    if (items.includes(repo)) { setMessage('This repository is already saved.'); return }
    if (items.length >= WATCHLIST_LIMIT) { setMessage('Your watchlist is full. Remove a repository first.'); return }
    onToggle(repo)
    setName('')
    setMessage('Repository added. Use Analyse to check its current GitHub activity.')
  }

  return <>
    <section className="glass panel">
      <h2>Your personal radar</h2>
      <p>Save repositories from Explore or Repository health, or add one by name. Saved entries stay in this browser; no account or automatic tracking is required.</p>
      <form className="health-form" onSubmit={add}>
        <label>GitHub repository (owner/name)<input required maxLength={140} value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. pandas-dev/pandas" /></label>
        <button className="action" disabled={!name.trim()}>Add repository</button>
      </form>
      <p className="data-note" role="status">{message || `${items.length} of ${WATCHLIST_LIMIT} saved · Names added manually are verified only when analysed.`}</p>
    </section>
    <section className="glass panel">
      <h2>Saved repositories · {items.length}</h2>
      {!items.length ? <div className="empty">Nothing on your radar yet. Save a repository to get started.</div> : <div className="results">{items.map(repo=><article className="result" key={repo}>
        <div><a href={`https://github.com/${repo}`} target="_blank" rel="noreferrer">{repo} ↗</a><small>Saved locally · Analyse for current activity</small></div>
        <div className="watch-actions"><button type="button" className="action" onClick={()=>onInspect(repo)}>Analyse</button><button type="button" className="watch-button" aria-label={`Remove ${repo} from watchlist`} onClick={()=>onToggle(repo)}>Remove</button></div>
      </article>)}</div>}
    </section>
  </>
}
