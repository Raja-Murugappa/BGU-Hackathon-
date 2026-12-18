import { useEffect, useRef, useState } from 'react'
import { stockPhoto } from '../ui.jsx'
import { HOME, SIDE, useUser } from '../session.js'

const NAME = [['Startup', 'text-white'], ['Bridge', 'text-sun-400']]
/* How StartupBridge works, in short lines. Written for this site, not quotes from real people. */
const QUOTES = [
  'Every claim is checked against a document before it counts.',
  'The checks suggest a startup. An officer chooses one.',
  'A startup registers once and can then apply to any department.',
  'If a number is missing from the records, a person looks it up.',
  'Instructions hidden in an upload are reported and ignored.',
]

/* The six steps, each opening that step of the transport sample. */
const STEPS = [
  ['problem', 'Problem', 'A department writes what is going wrong and what it can spend.'],
  ['requirements', 'Requirements', 'The text becomes requirement cards and a list of documents.'],
  ['submissions', 'Applications', 'Startups upload their documents and type the key values.'],
  ['checks', 'Checks', 'Records, documents, cost, maths and patents are checked.'],
  ['results', 'Evidence', 'Every result shows the file or record behind it.'],
  ['decision', 'Decision', 'The officer chooses a startup and writes down why.'],
]

/* What is checked, each shown with a representative photo that links to a sample product. */
const CHECKS = [
  ['PPS3', 'Company records', 'Registration, DPIIT recognition, GST and the debarment list.'],
  ['PHC1', 'Documents', 'Typed values are looked for in the file they came from.'],
  ['PTR1', 'Cost and specifications', 'Three-year cost, reference prices and battery maths.'],
  ['PAG2', 'Patents and licences', 'Who owns them, whether they are valid and whether they fit.'],
]

export default function Hero() {
  return (
    <div className="page-in">
      <Banner />

      <section aria-labelledby="how" className="mx-auto max-w-7xl px-4 pt-8 sm:px-6">
        <h2 id="how" className="page-title border-b border-deep-900 pb-3">From problem to choice</h2>
        <ol className="grid grid-cols-2 gap-x-4 sm:grid-cols-3 lg:grid-cols-6 lg:gap-x-0">
          {STEPS.map(([key, title, text], i) => (
            <li key={key} className="border-b border-slate-300 lg:border-b-0 lg:border-l lg:first:border-l-0">
              <a href={`#/p/demo-transport/${key}`} className="group block h-full py-4 hover:bg-white lg:px-3">
                <span className="font-display block text-7xl leading-none text-sun-600">{i + 1}</span>
                <span className="heading mt-2 block text-lg font-semibold tracking-[-0.02em] text-deep-900 group-hover:underline">{title}</span>
                <span className="small block">{text}</span>
              </a>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="what" className="mx-auto max-w-7xl px-4 pt-6 sm:px-6">
        <h2 id="what" className="page-title border-b border-deep-900 pb-3">What gets checked</h2>
        <ul className="grid grid-cols-2 gap-4 pt-4 lg:grid-cols-4">
          {CHECKS.map(([id, title, text]) => (
            <li key={id}>
              <Photo id={id} className="h-28 sm:h-40" />
              <h3 className="heading mt-2 text-lg font-semibold tracking-[-0.02em] text-deep-900">{title}</h3>
              <p className="small">{text}</p>
            </li>
          ))}
        </ul>
        <p className="small mt-3">Photos are representative. Each one opens a sample product page, where its photographer is credited.</p>
      </section>
    </div>
  )
}

/* Two separate doors: government officers and startups each log in on their own side. */
function Actions() {
  const user = useUser()
  return (
    <div className="mt-6 flex flex-wrap items-center gap-3">
      {user ? (
        <>
          <a className="btn" href={HOME[user.role]}>Open the {SIDE[user.role].toLowerCase()} portal</a>
          {user.role === 'government'
            ? <a className="btn-plain" href="#/new">Post a problem</a>
            : <a className="btn-plain" href="#/portal">Apply to a problem</a>}
        </>
      ) : (
        <>
          <a className="btn" href="#/login/government">Government log in</a>
          <a className="btn-plain" href="#/login/startup">Startup log in</a>
        </>
      )}
      <a className="px-2 text-sm text-deep-100 underline underline-offset-4 hover:text-white" href="#/recognition">See who was chosen</a>
    </div>
  )
}

function Banner() {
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
    <section className="on-dark overflow-hidden bg-deep-800 text-white">
      <div className="mx-auto grid max-w-6xl items-center gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[minmax(0,11fr)_minmax(0,9fr)]">
        <div>
          <h1 className="hero-name font-display text-[2.75rem] font-semibold leading-[1.05] tracking-[-0.03em] sm:text-7xl" aria-label="StartupBridge">
            {NAME.map(([word, colour]) => (
              <span key={word} className={colour} aria-hidden="true">
                {[...word].map((ch) => <span key={n} className="hero-letter" style={{ animationDelay: `${(n++) * 55}ms` }}>{ch}</span>)}
              </span>
            ))}
          </h1>
          <p className="mt-4 max-w-[60ch] text-lg leading-7 text-deep-100">
            Government departments post a problem. Startups answer with products and the documents behind them. Every claim is checked
            against those documents and the government records, and an officer makes the final choice.
          </p>

          <div className="hero-quote mt-6 max-w-xl border-l-2 border-deep-600 pl-4" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
            <blockquote key={quote} className="hero-quote-line min-h-[4.5rem] font-display text-xl italic leading-snug text-white sm:text-2xl" aria-live="polite">
              &ldquo;{QUOTES[quote]}&rdquo;
            </blockquote>
            <div className="mt-3 flex items-center gap-2">
              {QUOTES.map((q, i) => (
                <button key={q} type="button" onClick={() => setQuote(i)} aria-label={`Show line ${i + 1}`}
                  className={`h-1.5 w-5 rounded-sm ${i === quote ? 'bg-deep-100' : 'bg-deep-600 hover:bg-deep-200'}`} />
              ))}
            </div>
          </div>

          <Actions />
        </div>

        <figure className="hidden sm:block">
          <div className="hero-stage relative h-[18rem]" onMouseMove={tilt} onMouseLeave={reset} aria-hidden="true">
            <div ref={stack} className="hero-stack absolute inset-0">
              <div className="hero-angle absolute inset-0">
                <Sheet z={-80} x={-130} y={-48} title="Lab test report" rows={['Lab LAB-DEMO-1101', 'Alert delay 8 s', 'Report date 2026-02-28']}
                  found="Found in the report" />
                <Sheet z={0} x={-35} y={-12} title="AIS-140 certificate" rows={['Number AIS-DEMO-6001', 'Model BT-140X', 'Valid till 2028-12-31']}
                  found="Matches the records" />
                <Sheet z={80} x={60} y={28} title="Product datasheet" rows={['Battery 5,000 mAh', 'Average current 300 mA', 'Update rate 5 s']}
                  found="Found in the datasheet" />
              </div>
            </div>
          </div>
          <figcaption className="mt-3 text-center text-sm text-deep-100">
            Three documents from a sample product, the <a className="underline underline-offset-2 hover:text-white" href="#/product/PTR1">BT-140X bus tracker</a>.
          </figcaption>
        </figure>
      </div>
    </section>
  )
}

/* One document in the 3D stack. */
function Sheet({ z, x, y, title, rows, found }) {
  return (
    <div className="hero-sheet absolute left-1/2 top-1/2 w-60 rounded-lg border border-slate-200 bg-white p-4 text-slate-900"
      style={{ transform: `translate(-50%, -50%) translate3d(${x}px, ${y}px, ${z}px)` }}>
      <div className="font-bold text-deep-900">{title}</div>
      <ul className="mt-2 text-sm">{rows.map((r) => <li key={r} className="border-b border-slate-200 py-1.5">{r}</li>)}</ul>
      <div className="mt-2 text-sm font-semibold text-green-800">{found}</div>
    </div>
  )
}

function Photo({ id, className }) {
  const photo = stockPhoto(id)
  if (!photo) return null
  return (
    <a href={`#/product/${id}`} className={`card-link block min-h-0 overflow-hidden ${className}`}>
      <img src={`/products/${photo.file}`} alt={photo.shows} className="h-full w-full object-cover" />
    </a>
  )
}
