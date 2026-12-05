import { useEffect, useRef, useState } from 'react'
import { normalizeRepository } from './watchlist.mjs'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const date = value => value ? new Date(value).toLocaleString() : 'Unavailable'
const count = value => value == null ? '—' : value.toLocaleString()

export default function RepositoryHealth({initialRepository, watchlist, onToggle}) {
  const [repository, setRepository] = useState(initialRepository)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const controller = useRef(null)
  useEffect(() => () => controller.current?.abort(), [])
  async function submit(e) {
    e.preventDefault()
    controller.current?.abort()
    const request = new AbortController()
    controller.current = request
    setLoading(true); setError(''); setResult(null)
    try {
      const query = new URLSearchParams({repository:repository.trim()})
      const response = await fetch(`${API}/api/repository-health?${query}`, {signal:request.signal})
      const body = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`)
      if (!request.signal.aborted) setResult(body)
    } catch (err) {
      if (!request.signal.aborted) setError(err instanceof TypeError ? 'Cannot connect to DevRadar API.' : err.message)
    } finally {
      if (!request.signal.aborted) setLoading(false)
    }
  }
  const repo = result?.repository
  const commits = result?.commits
  const issues = result?.issues
  const releases = result?.releases
  return <>
    <section className="glass panel">
      <h2>Inspect a public repository</h2>
      <p>Explore maintenance signals before choosing a dependency or contribution. This is descriptive analysis, not a prediction.</p>
      <form className="health-form" onSubmit={submit}>
        <label>GitHub repository (owner/name)<input required maxLength={140} value={repository} onChange={e=>setRepository(e.target.value)} placeholder="pallets/flask"/></label>
        <button className="action" disabled={loading || !repository.trim()}>{loading?'Analysing…':'Analyse repository'}</button>
      </form>
      <p className="data-note">Public repositories only · Results cached for up to two minutes.</p>
      {error&&<p className="error" role="alert">{error}</p>}
    </section>
    {loading&&<section className="glass panel"><div className="empty" role="status">Fetching repository activity from GitHub…</div></section>}
    {result&&<>
      <section className="glass panel health-overview">
        <div className="rec-title"><h2><a href={repo.url} target="_blank" rel="noreferrer">{repo.name} ↗</a></h2><span className="health-tag">{repo.archived===true?'Archived':repo.archived===false?'Not archived':'Archive status unknown'}</span></div>
        <div className="watch-actions health-save"><button type="button" className="watch-button" aria-pressed={watchlist.includes(normalizeRepository(repo.name))} onClick={()=>onToggle(repo.name)}>{watchlist.includes(normalizeRepository(repo.name))?'★ Saved to watchlist':'☆ Save to watchlist'}</button></div>
        <p>{repo.description || 'No description provided.'}</p>
        <p className="data-note">{repo.language || 'Language unspecified'} · Default branch: {repo.default_branch || 'Unavailable'} · Last push: {date(repo.pushed_at)}</p>
        <p className="data-note">Fetched {date(result.fetched_at)}</p>
      </section>
      <section className="metrics health-metrics" aria-label="Repository indicators">
        {[{label:'Stars',value:count(repo.stars),note:'Current GitHub count'}, {label:'Forks',value:count(repo.forks),note:'Current GitHub count'}, {label:'Commits · last 30 days',value:commits?`${count(commits.count)}${commits.has_more?'+':''}`:'—',note:'Default branch · up to 100 returned'}, {label:'Identified commit authors',value:commits?count(commits.identified_authors):'—',note:'Distinct linked GitHub accounts in commit sample'}, {label:'Closed share · issue sample',value:issues?.closed_fraction!=null?`${(issues.closed_fraction*100).toFixed(1)}%`:'—',note:issues?`${issues.closed} closed / ${issues.issues_sampled} issues`:'Sample unavailable'}, {label:'Median days to close',value:count(issues?.median_days_to_close),note:issues?`${issues.timed_closed_issues} closed issues with valid timestamps`:'Sample unavailable'}].map(m=><article className="glass metric" key={m.label}><p>{m.label}</p><strong>{m.value}</strong><small>{m.note}</small></article>)}
      </section>
      <section className="glass panel">
        <h2>Issue activity</h2>
        {issues?<><p>{issues.issues_sampled} issues from {issues.entries_sampled} recent issue/PR entries, excluding pull requests. {issues.has_more?'More entries exist beyond this sample.':''}</p><div className="health-legend"><span>Closed: {issues.closed}</span><span>Open: {issues.open}</span></div>{issues.issues_sampled>0&&<div className="insight-track" aria-hidden="true"><div style={{width:`${issues.closed_fraction*100}%`}}/></div>}<p className="data-note">Recently created sample, not a repository-wide resolution rate. Closed does not necessarily mean fixed.</p></>:<div className="empty">Issue data unavailable.</div>}
      </section>
      <section className="glass panel">
        <h2>Release activity</h2>
        {releases?<><p>{releases.published_in_sample} published releases in the {releases.entries_sampled} returned entries{releases.has_more?' (additional entries exist)':''}.</p>{releases.latest_in_sample?<p>Most recent publication in sample: <strong>{releases.latest_in_sample.tag || 'Unnamed release'}</strong> · {date(releases.latest_in_sample.published_at)}{releases.latest_in_sample.prerelease?' · Prerelease':''}</p>:<p>No published releases in this sample.</p>}<p className="data-note">GitHub releases only; tags and package-registry releases are not included.</p></>:<div className="empty">Release data unavailable.</div>}
      </section>
      <section className="glass panel">
        <h2>Interpretation & limitations</h2>
        <ul className="insight-limitations"><li>Commit counts describe the default branch only; identified authors may include bots and omit unlinked accounts.</li><li>Issue statistics are bounded samples and may be biased toward recently opened issues.</li><li>Stars and forks measure interest, not reliability or security.</li><li>No maintenance prediction or health grade is calculated.</li>{result.warnings.map(w=><li key={w}>{w}</li>)}</ul>
      </section>
    </>}
  </>
}
