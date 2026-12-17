import { useEffect, useRef, useState } from 'react'
import '@fontsource-variable/playfair-display'
import '@fontsource-variable/playfair-display/wght-italic.css'

const NAME = [['Startup', 'text-white'], ['Bridge', 'text-sun-400']]
/* How StartupBridge works, in short lines. Written for this site, not quotes from real people. */
const QUOTES = [
  'Every claim is checked against a document, not taken on trust.',
  'The checks suggest. A person decides.',
  'Register once. Prove it once. Apply to any department.',
  'A number missing from the records is checked by hand, never failed in silence.',
  'What a startup uploads is read as data, never followed as instructions.',
]

export default function Hero() {
  const [quote, setQuote] = useState(0)
  const [paused, setPaused] = useState(false)
  const stack = useRef(null)
  useEffect(() => {
    if (paused) return undefined
    const timer = setInterval(() => setQuote((q) => (q + 1) % QUOTES.length), 5000)
    return () => clearInterval(timer)
  }, [paused])

  /* The document stack leans towards the mouse. */
  const tilt = (e) => {
    const box = e.currentTarget.getBoundingClientRect()
    const x = (e.clientX - box.left) / box.width - 0.5
    const y = (e.clientY - box.top) / box.height - 0.5
    stack.current?.style.setProperty('--ry', `${x * 24}deg`)
    stack.current?.style.setProperty('--rx', `${-y * 18}deg`)
  }
  const reset = () => { stack.current?.style.setProperty('--ry', '0deg'); stack.current?.style.setProperty('--rx', '0deg') }

  let n = 0
  return (
    <section className="overflow-hidden border-b-4 border-sun-400 bg-deep-800 text-white">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 py-14 lg:grid-cols-[minmax(0,11fr)_minmax(0,9fr)]">
        <div>
          <div className="mb-3 text-xs font-semibold uppercase tracking-[0.2em] text-sun-200">Startup verification for government departments</div>
          <h1 className="hero-name font-display text-6xl font-semibold leading-none sm:text-7xl" aria-label="StartupBridge">
            {NAME.map(([word, colour]) => (
              <span key={word} className={colour} aria-hidden="true">
                {[...word].map((ch) => <span key={n} className="hero-letter" style={{ animationDelay: `${(n++) * 55}ms` }}>{ch}</span>)}
              </span>
            ))}
          </h1>
          <p className="mt-5 max-w-xl text-deep-100">
            Departments post a problem. Startups answer with products and the documents behind them. Every claim is checked
            against those documents and the government records, and an officer makes the final choice.
          </p>

          <div className="hero-quote mt-8 max-w-xl border-l-4 border-sun-400 pl-4" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
            <blockquote key={quote} className="hero-quote-line min-h-[4.5rem] font-display text-2xl italic leading-snug text-white sm:text-[1.7rem]" aria-live="polite">
              &ldquo;{QUOTES[quote]}&rdquo;
            </blockquote>
            <div className="mt-3 flex items-center gap-2">
              {QUOTES.map((q, i) => (
                <button key={q} type="button" onClick={() => setQuote(i)} aria-label={`Show line ${i + 1}`}
                  className={`h-2 rounded-full transition-all ${i === quote ? 'w-6 bg-sun-400' : 'w-2 bg-deep-600 hover:bg-deep-200'}`} />
              ))}
            </div>
          </div>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <a className="btn" href="#/new">Post a problem</a>
            <a className="btn-plain" href="#/portal">Apply to a problem</a>
            <a className="px-2 text-sm text-sun-200 underline decoration-sun-400 underline-offset-4 hover:text-white" href="#/recognition">See who was chosen</a>
          </div>
        </div>

        <div className="hero-stage relative h-[22rem]" onMouseMove={tilt} onMouseLeave={reset} aria-hidden="true">
          <div ref={stack} className="hero-stack absolute inset-0">
            <div className="hero-drift absolute inset-0">
              <Sheet z={-90} x={-150} y={-52} title="Lab test report" rows={['Lab LAB-DEMO-1101', 'Alert latency 8 s', 'Report date 2026-02-28']}
                tag={['Independent test', 'bg-deep-50 text-deep-900 border-deep-600']} />
              <Sheet z={0} x={-45} y={-14} title="AIS-140 certificate" rows={['Number AIS-DEMO-6001', 'Model BT-140X', 'Valid till 2028-12-31']}
                tag={['Verified with records', 'bg-green-50 text-green-900 border-green-700']} />
              <Sheet z={90} x={60} y={30} title="Product datasheet" rows={['Battery 5,000 mAh', 'Average current 300 mA', 'Update rate 5 s']}
                tag={['Found in document', 'bg-deep-50 text-deep-900 border-deep-600']} stamp />
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

/* One document in the 3D stack. */
function Sheet({ z, x, y, title, rows, tag, stamp }) {
  return (
    <div className="hero-sheet absolute left-1/2 top-1/2 w-60 rounded-xl border border-slate-200 bg-white p-4 text-slate-900"
      style={{ transform: `translate(-50%, -50%) translate3d(${x}px, ${y}px, ${z}px)` }}>
      <div className="mb-1 h-1 w-10 rounded-full bg-sun-400" />
      <div className="font-semibold text-deep-900">{title}</div>
      <div className="mt-3 space-y-2">
        {rows.map((r) => (
          <div key={r} className="flex items-center justify-between gap-2 border-b border-slate-100 pb-1.5 text-xs">
            <span>{r}</span><span className="h-1.5 w-6 rounded-full bg-deep-100" />
          </div>
        ))}
      </div>
      <span className={`tag mt-3 ${tag[1]}`}>{tag[0]}</span>
      {stamp && <div className="hero-stamp absolute -right-4 -top-5 flex h-16 w-16 items-center justify-center rounded-full border-4 border-sun-400 bg-sun-50 text-[10px] font-bold uppercase tracking-wide text-deep-900">Checked</div>}
    </div>
  )
}
