import { useState } from 'react'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const packages = ['numpy', 'pandas', 'polars', 'duckdb', 'flask', 'fastapi', 'scikit-learn', 'requests', 'pytest', 'pydantic']
const number = n => Number(n).toLocaleString(undefined, {maximumFractionDigits: 0})
const short = n => Intl.NumberFormat(undefined, {notation:'compact',maximumFractionDigits:1}).format(n)
const modelName = m => m === 'linear_regression' ? 'Linear Regression' : 'Last-week baseline'

function DownloadChart({history, forecast}) {
  const points = [...history, ...forecast]
  const [selected, setSelected] = useState(null)
  const active = Math.min(selected ?? history.length-1, points.length-1)
  const point = points[active]
  const max = Math.max(1, ...points.map(p=>p.downloads)) * 1.1
  const x = i => 65 + i * 650 / Math.max(1, points.length-1)
  const y = value => 220 - value / max * 195
  const line = (data, offset=0) => data.map((p,i)=>`${x(i+offset)},${y(p.downloads)}`).join(' ')
  const last = history.length - 1
  const labels = [...new Set([0, Math.floor(last/2), last, points.length-1])]
  return <div className="forecast-chart">
    <div className="chart-readout" aria-live="polite"><div><small>{active < history.length ? 'Observed' : 'Forecast'} · Week starting {point.week} (UTC)</small><strong>{number(point.downloads)} downloads</strong></div><span>Explore a week</span></div>
    <svg viewBox="0 0 740 260" role="img" aria-label="Weekly package downloads and four-week forecast. Exact values are available in the table below.">
      <rect x={x(last)} y="15" width={715-x(last)} height="205" fill="var(--selected)" opacity=".45"/>
      {[0,.25,.5,.75,1].map(f=><g key={f}><line x1="65" x2="715" y1={y(max*f)} y2={y(max*f)} stroke="currentColor" opacity=".12"/><text x="56" y={y(max*f)+4} textAnchor="end" fill="var(--muted)" fontSize="11">{short(max*f)}</text></g>)}
      <polyline points={line(history)} fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinejoin="round"/>
      <polyline points={line([history[last],...forecast],last)} fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeDasharray="7 5"/>
      <line x1={x(last)} x2={x(last)} y1="15" y2="220" stroke="currentColor" strokeDasharray="3 5" opacity=".35"/>
      {forecast.map((p,i)=><circle key={p.week} cx={x(last+1+i)} cy={y(p.downloads)} r="3" fill="var(--accent)"/>)}
      <line x1={x(active)} x2={x(active)} y1="15" y2="220" stroke="var(--accent)" opacity=".5" strokeDasharray="3 4"/>
      <circle cx={x(active)} cy={y(point.downloads)} r="5" fill="var(--accent)" stroke="var(--base)" strokeWidth="2"/>
      {points.map((p,i)=><rect key={p.week} x={x(i)-325/Math.max(1,points.length-1)} y="15" width={650/Math.max(1,points.length-1)} height="205" fill="transparent" onPointerEnter={()=>setSelected(i)} onClick={()=>setSelected(i)}/>)}
      {labels.map(i=><text key={i} x={x(i)} y="244" textAnchor={i===0?'start':i===points.length-1?'end':'middle'} fill="var(--muted)" fontSize="10">{points[i].week}</text>)}
    </svg>
    <label className="chart-slider">Select week<input type="range" min="0" max={points.length-1} value={active} onChange={e=>setSelected(Number(e.target.value))} aria-valuetext={`${point.week}, ${number(point.downloads)} downloads`}/></label>
    <div className="forecast-legend"><span><i/> Observed downloads</span><span><i className="dashed"/> Forecast</span></div>
  </div>
}

export default function Forecasts() {
  const [pkg,setPkg] = useState('pandas')
  const [data,setData] = useState(null)
  const [loading,setLoading] = useState(false)
  const [error,setError] = useState('')
  async function run(event) {
    event.preventDefault()
    setLoading(true); setData(null); setError('')
    try {
      const res = await fetch(`${API}/api/package-forecast?${new URLSearchParams({package:pkg})}`)
      const body = await res.json()
      if (!res.ok) throw new Error(typeof body.detail==='string'?body.detail:`Request failed (${res.status})`)
      setData(body)
    } catch(e) { setError(e instanceof TypeError?'Cannot connect to the backend. Check that FastAPI is running.':e.message) }
    finally { setLoading(false) }
  }
  return <>
    <section className="glass panel">
      <h2>Explore Python package momentum</h2>
      <p>Forecast weekly PyPI downloads from observed history, using a four-week prediction horizon.</p>
      <form className="health-form" onSubmit={run}><label>Python package<select className="forecast-select" value={pkg} disabled={loading} onChange={e=>setPkg(e.target.value)}>{packages.map(p=><option key={p}>{p}</option>)}</select></label><button className="action" disabled={loading}>{loading?'Loading history…':'Generate forecast'}</button></form>
      <p className="data-note">Source: <a href="https://pypistats.org/" target="_blank" rel="noreferrer">PyPI Stats</a> · Known mirrors excluded · Cached for 24 hours.</p>
    </section>
    {error && <p className="glass error" role="alert">{error}</p>}
    {loading && <div className="glass empty" role="status">Retrieving real history and evaluating models…</div>}
    {!data&&!loading&&!error&&<div className="glass empty">Choose a package to generate an experimental forecast.</div>}
    {data && <>
      <section className="metrics health-metrics"><article className="glass metric"><p>{data.package} · Recent 4 weeks</p><strong>{short(data.recent_four_weeks_downloads)}</strong><small>Observed downloads</small></article><article className="glass metric"><p>Forecast · Next 4 weeks</p><strong>{short(data.forecast_four_weeks_downloads)}</strong><small>Experimental estimate after last observation</small></article><article className="glass metric"><p>Complete weeks</p><strong>{data.history.length}</strong><small>Consecutive UTC weeks</small></article></section>
      <section className="glass panel"><h2>Weekly download trajectory</h2><p>Solid history and dashed forecast · {modelName(data.selected_model)}</p><DownloadChart key={data.package+data.fetched_at} history={data.history} forecast={data.forecast}/><p className="data-note">Last observed week ended {data.last_observed_week_end} (UTC). Retrieved {new Date(data.fetched_at).toLocaleString()}.</p><details><summary>View weekly download values</summary><div className="insight-table-wrap"><table className="insight-table"><thead><tr><th>Week starting (UTC)</th><th>Type</th><th>Downloads</th></tr></thead><tbody>{[...data.history.map(p=>({...p,type:'Observed'})),...data.forecast.map(p=>({...p,type:'Forecast'}))].map(p=><tr key={p.week}><td>{p.week}</td><td>{p.type}</td><td>{number(p.downloads)}</td></tr>)}</tbody></table></div></details></section>
      <section className="glass panel"><h2>Model evaluation</h2><p>Mean absolute error (MAE), downloads per week. Lower is better. Selected on validation, not test performance.</p><div className="insight-table-wrap"><table className="insight-table"><thead><tr><th>Validation model</th><th>MAE</th></tr></thead><tbody>{Object.entries(data.validation_mae).map(([m,v])=><tr key={m}><td>{modelName(m)}{m===data.selected_model?' (selected)':''}</td><td>{number(v)}</td></tr>)}</tbody></table><table className="insight-table"><thead><tr><th>Held-out test</th><th>MAE</th></tr></thead><tbody><tr><td>{modelName(data.selected_model)} (selected)</td><td>{number(data.test_mae)}</td></tr><tr><td>Last-week baseline</td><td>{number(data.test_baseline_mae)}</td></tr></tbody></table></div><p>{data.test_mae<data.test_baseline_mae?'Selected model beat the baseline on this test window.':data.test_mae>data.test_baseline_mae?'Selected model underperformed the baseline on this test window.':'Selected model tied the baseline on this test window.'}</p><p className="data-note">Train: {data.split.train} weeks · Validation: {data.split.validation} · Test: {data.split.test} (starting {data.test_start}). Test refit uses training and validation weeks; future refit uses all observed weeks.</p></section>
      <section className="glass panel"><h2>Interpretation & limitations</h2><ul className="insight-limitations">{data.limitations.map(t=><li key={t}>{t}</li>)}</ul></section>
    </>}
  </>
}
