import { useEffect, useRef, useState } from 'react'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const languages = ['Python', 'JavaScript', 'TypeScript', 'Java', 'Go', 'Rust', 'All']

export default function Recommendations() {
  const [skills, setSkills] = useState('')
  const [interests, setInterests] = useState('')
  const [language, setLanguage] = useState('Python')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const controller = useRef(null)
  useEffect(() => () => controller.current?.abort(), [])
  async function submit(e) {
    e.preventDefault()
    if (!skills.trim()) { setError('Enter at least one skill.'); return }
    controller.current?.abort()
    const request = new AbortController()
    controller.current = request
    setLoading(true); setError(''); setResult(null)
    try {
      const query = new URLSearchParams({skills:skills.trim(), interests:interests.trim(), language})
      const response = await fetch(`${API}/api/recommendations?${query}`, {signal:request.signal})
      const body = await response.json()
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`)
      if (!request.signal.aborted) setResult(body)
    } catch (err) {
      if (!request.signal.aborted) setError(err instanceof TypeError ? 'Cannot connect to the DevRadar backend.' : err.message)
    } finally {
      if (!request.signal.aborted) setLoading(false)
    }
  }
  return <>
    <section className="glass panel rec-intro">
      <h2>Find your next contribution</h2>
      <p>Describe what you know and what you want to work on. DevRadar searches up to 220 public issue candidates across recent and skill-specific searches, then ranks their text relevance.</p>
      <form className="rec-form" onSubmit={submit}>
        <label>Programming language<select value={language} onChange={e=>setLanguage(e.target.value)}>{languages.map(l=><option key={l}>{l}</option>)}</select></label>
        <label>Skills <input value={skills} onChange={e=>setSkills(e.target.value)} placeholder="Python, Pandas, SQL" maxLength={200} required/></label>
        <label className="rec-wide">Interests (optional)<input value={interests} onChange={e=>setInterests(e.target.value)} placeholder="Data analysis, API testing, documentation" maxLength={200}/></label>
        <button className="action rec-wide" disabled={loading || !skills.trim()}>{loading?'Matching issues…':'Find my matches'}</button>
      </form>
      <p className="data-note">Only enter technical skills and interests, not private information. Results are text similarity, not difficulty or acceptance predictions.</p>
    </section>
    <section className="glass panel" aria-busy={loading}>
      <h2>On your radar</h2>
      {error&&<p className="error" role="alert">{error}</p>}
      {loading?<div className="empty" role="status">Searching and ranking GitHub issues…</div>:result?<>
        <p>{result.items.length} text matches from {result.sample_size} unique GitHub search candidates · {result.method}</p>
        <p className="data-note">Up to 2 results per repository · {result.repository_count ?? 0} repositories · Title weighted 65%, description 35%. A selected language alone is not counted as a match when more specific terms are provided.</p>
        <p className="data-note">Fetched {new Date(result.fetched_at).toLocaleString()}{result.stale?' · Showing cached results because fresh data is temporarily unavailable. Verify issue availability on GitHub.':''}{result.incomplete?' · GitHub reported incomplete results.':''}{result.partial?' · Some targeted searches failed; showing partial results.':''}</p>
        {result.items.length? <div className="results">{result.items.map(item=><article className="rec-result" key={item.id}>
          <div className="rec-title"><div><small>{item.repository}</small><a href={item.url} target="_blank" rel="noreferrer">{item.title} ↗</a></div><strong>{item.similarity.toFixed(3)}</strong></div>
          <div className="insight-track" aria-hidden="true"><div style={{width:`${item.similarity*100}%`}}/></div>
          <small>Weighted text similarity (0–1) · {item.comments} comments · Check availability on GitHub</small>
          <div className="rec-tags" aria-label="Matched terms">{item.matched_terms.map(term=><span key={term}>{term}</span>)}</div>
        </article>)}</div>:<div className="empty">No relevant text matches in this sample. Try other technical skills or a different language.</div>}
      </>:!error&&<div className="empty">Enter your skills to discover matching issues.</div>}
    </section>
  </>
}
