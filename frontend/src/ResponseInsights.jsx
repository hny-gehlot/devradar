import { useEffect, useState } from 'react'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const pct = x => `${(x * 100).toFixed(1)}%`
const decimal = x => x.toFixed(3)
const names = {prior_baseline:'Prior baseline',repository_logistic:'Repository-only Logistic Regression',logistic_regression:'Logistic Regression',random_forest:'Random Forest'}

export default function ResponseInsights() {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState({revision:-1, data:null, error:''})
  const loading = result.revision !== revision
  const data = loading ? null : result.data
  useEffect(() => {
    const controller = new AbortController()
    let active = true
    async function load() {
      try {
        const response = await fetch(`${API}/api/response-insights`, {signal:controller.signal})
        const body = await response.json()
        if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Model unavailable')
        if (active) setResult({revision,data:body,error:''})
      } catch (error) {
        if (active) setResult({revision,data:null,error:error.message})
      }
    }
    load()
    return () => { active = false; controller.abort() }
  }, [revision])
  return <>
    <section className="glass panel">
      <div className="insight-heading"><div><h2>New issue response estimates</h2><p>Experimental probability of a qualifying repository-team response within seven days of creating an issue now. Not a remaining-wait prediction for existing issues.</p></div><button className="action" disabled={loading} onClick={()=>setRevision(x=>x+1)}>Refresh</button></div>
      {loading?<div className="empty" role="status">Loading trained model…</div>:!data?<div className="empty" role="alert">{result.error || 'Model unavailable'}</div>:<>
        <p className="data-note">{names[data.selected_model] || data.selected_model} · {data.dataset.n} historical records · {new Date(data.as_of).toLocaleString()}</p>
        {data.predictions.map(r=><div className="insight-row" key={r.repository}><a href={`https://github.com/${r.repository}`} target="_blank" rel="noreferrer">{r.repository} ↗</a><div className="insight-track" aria-hidden="true"><div style={{width:pct(r.probability)}} /></div><strong>{pct(r.probability)}</strong></div>)}
        <p className="data-note">Only repositories represented in model fitting are shown. Estimates are not independently calibrated.</p>
      </>}
    </section>
    {data&&<><section className="glass panel"><h2>Held-out model evaluation</h2><p>Chronological test set: {data.test_metrics.n} issues. The model was selected using validation Brier score, not test performance.</p><div className="insight-table-wrap"><table className="insight-table"><thead><tr><th>Metric</th><th>Model</th><th>Baseline</th></tr></thead><tbody>{[['Accuracy','accuracy',pct],['F1','f1',decimal],['ROC-AUC','roc_auc',decimal],['Brier score','brier_score',decimal]].map(([label,key,format])=><tr key={key}><th scope="row">{label}</th><td>{format(data.test_metrics[key])}</td><td>{format(data.baseline[key])}</td></tr>)}</tbody></table></div></section><section className="glass panel"><h2>Model limitations</h2><ul className="insight-limitations">{data.limitations.map(x=><li key={x}>{x}</li>)}</ul></section></>}
  </>
}
