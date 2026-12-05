import { useState } from 'react'

const paths = {
  Overview: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  Explore: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M16 8l-2 6-6 2 2-6z',
  Opportunities: 'M8 6l-6 6 6 6 M16 6l6 6-6 6 M14 4l-4 16',
  Recommendations: 'M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z',
  'Response insights': 'M3 12h4l3-7 4 14 3-7h4',
  'Repository health': 'M12 21s-9-5.8-9-12a5 5 0 0 1 9-3 5 5 0 0 1 9 3c0 6.2-9 12-9 12z M6 12h3l2-3 2 6 2-3h3',
  Forecasts: 'M3 3v18h18 M7 15l4-5 4 3 6-8 M17 5h4v4',
  Watchlist: 'M6 4h12v17l-6-4-6 4z',
  Search: 'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M15 15l6 6',
  Menu: 'M4 6h16 M4 12h16 M4 18h16',
  Arrow: 'M5 12h14 M13 6l6 6-6 6',
  Sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M19 5l-1 1 M6 18l-1 1',
  Moon: 'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11z',
}
export function PageIcon({name}) {
  return <svg className="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name] || paths.Overview}/></svg>
}
export function CommandPalette({dialogRef,pages,descriptions,onNavigate}) {
  const [query,setQuery] = useState('')
  const matches = pages.filter(p=>`${p} ${descriptions[p]}`.toLowerCase().includes(query.trim().toLowerCase()))
  function select(p) { dialogRef.current.close(); onNavigate(p) }
  return <dialog ref={dialogRef} className="command-palette glass" aria-labelledby="command-title" onClose={()=>setQuery('')}>
    <div className="panel-heading"><h2 id="command-title">Quick navigation</h2><button type="button" className="watch-button" onClick={()=>dialogRef.current.close()}>Close · Esc</button></div>
    <form className="command-search" onSubmit={e=>{e.preventDefault(); if(matches.length) select(matches[0])}}><PageIcon name="Search"/><input aria-label="Search DevRadar pages" placeholder="Search pages…" value={query} onChange={e=>setQuery(e.target.value)}/></form>
    <div className="command-results">{matches.map(p=><button key={p} type="button" onClick={()=>select(p)}><PageIcon name={p}/><span><strong>{p}</strong><small>{descriptions[p]}</small></span><PageIcon name="Arrow"/></button>)}{!matches.length&&<p className="data-note">No matching pages.</p>}</div>
    <p className="data-note">Enter opens the first result. Tab moves between pages. Esc closes.</p>
  </dialog>
}
