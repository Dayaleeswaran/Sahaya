import { useEffect, useState } from 'react'
import PanelIcon from './PanelIcon.jsx'
import './panel.css'

const TICKS_KEY = 'sahaya-ticks:'
const OFFICIAL = /^https:\/\/([a-z0-9-]+\.)*gov\.lk(\/|$)/i

function loadTicks(id) {
  try { return JSON.parse(sessionStorage.getItem(TICKS_KEY + id) || '[]') } catch { return [] }
}

function saveTicks(id, ticks) {
  try { sessionStorage.setItem(TICKS_KEY + id, JSON.stringify(ticks)) } catch { /* private mode */ }
}

function host(url) {
  try { return new URL(url).hostname.replace(/^www\./, '') } catch { return url }
}

function Checklist({ id, documents }) {
  const [ticks, setTicks] = useState(() => loadTicks(id))
  useEffect(() => setTicks(loadTicks(id)), [id])

  const toggle = (index) => {
    const next = ticks.includes(index) ? ticks.filter((i) => i !== index) : [...ticks, index]
    setTicks(next)
    saveTicks(id, next)
  }
  const ready = documents.filter((_, index) => ticks.includes(index)).length

  return (
    <section className="sp-block">
      <div className="sp-block-head">
        <h3>Bring these</h3>
        <span className="sp-count">{ready} of {documents.length} ready</span>
      </div>
      <div className="sp-progress" role="progressbar" aria-label="Documents ready" aria-valuemin="0"
        aria-valuemax={documents.length} aria-valuenow={ready}>
        <span style={{ width: `${documents.length ? (ready / documents.length) * 100 : 0}%` }} />
      </div>
      <ul className="sp-checklist">
        {documents.map((doc, index) => (
          <li key={index}>
            <label className={ticks.includes(index) ? 'done' : ''}>
              <input type="checkbox" checked={ticks.includes(index)} onChange={() => toggle(index)} />
              <span className="sp-box" aria-hidden="true"><PanelIcon name="check" /></span>
              <span>{doc}</span>
            </label>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Fact({ icon, label, children }) {
  if (!children) return null
  return (
    <div className="sp-fact">
      <PanelIcon name={icon} />
      <div><b>{label}</b><p>{children}</p></div>
    </div>
  )
}

function ServiceCard({ service, preview }) {
  const forms = (service.forms || []).filter((form) => OFFICIAL.test(form.url || ''))
  const approved = Boolean(service.approval)

  return (
    <article className="sp-service">
      <header className="sp-title">
        <span className={`sp-badge ${approved ? 'ok' : 'draft'}`}>
          {approved ? 'Approved by Sahaya officer' : 'Not yet checked by an officer'}
        </span>
        <h2>{service.service}</h2>
        {service.applies_when && <p>{service.applies_when}</p>}
      </header>

      {service.documents?.length > 0 && (
        preview
          ? <section className="sp-block"><h3>Bring these</h3><ul className="sp-plain">{service.documents.map((d, i) => <li key={i}>{d}</li>)}</ul></section>
          : <Checklist id={service.record_id || service.service} documents={service.documents} />
      )}

      <div className="sp-facts">
        <Fact icon="fee" label="Fee">{service.fees}</Fact>
        <Fact icon="clock" label="Time">{service.processing_time}</Fact>
        <Fact icon="pin" label="Where">{service.where_to_apply}</Fact>
      </div>

      {service.steps?.length > 0 && (
        <section className="sp-block">
          <h3>Steps</h3>
          <ol className="sp-steps">{service.steps.map((step, index) => <li key={index}>{step}</li>)}</ol>
        </section>
      )}

      {forms.length > 0 && (
        <section className="sp-block">
          <h3>Official forms</h3>
          <div className="sp-forms">
            {forms.map((form) => (
              <a key={form.url} className="sp-form" href={form.url} target="_blank" rel="noopener noreferrer">
                <PanelIcon name="form" />
                <span><b>{form.name}</b>{form.number && <small>{form.number}</small>}</span>
                <PanelIcon name="download" />
              </a>
            ))}
          </div>
        </section>
      )}

      {service.source_url && (
        <footer className="sp-source">
          <span>Source</span>
          <a href={service.source_url} target="_blank" rel="noopener noreferrer">
            {(service.source_title || host(service.source_url)).replace(/ \(official website; not yet checked by an officer\)$/, '')}
          </a>
        </footer>
      )}
    </article>
  )
}

function OfficeCard({ office }) {
  const phone = (office.phone || '').replace(/[^\d+]/g, '')
  return (
    <article className="sp-office">
      <div className="sp-office-head">
        <PanelIcon name="office" />
        <div>
          <small>Your office{office.place ? ` for ${office.place}` : ''}</small>
          <h3>{office.office}</h3>
          {office.district && <p>{office.district} district</p>}
        </div>
      </div>
      <dl>
        {office.address && <><dt>Address</dt><dd>{office.address}</dd></>}
        {office.phone && <><dt>Phone</dt><dd><a href={`tel:${phone}`}>{office.phone}</a></dd></>}
        {office.hours && <><dt>Hours</dt><dd>{office.hours}</dd></>}
      </dl>
      <div className="sp-office-actions">
        {office.map_link && (
          <a className="sp-btn" href={office.map_link} target="_blank" rel="noopener noreferrer"><PanelIcon name="map" /> Open in Maps</a>
        )}
        {office.phone && <a className="sp-btn ghost" href={`tel:${phone}`}><PanelIcon name="phone" /> Call</a>}
      </div>
      {office.source_summary && <p className="sp-note">{office.source_summary}</p>}
      <p className="sp-note strong">Please call the office to confirm before you travel.</p>
    </article>
  )
}

/**
 * The live "service desk" panel: the service checklist, key facts, official forms, the office card and the source.
 * Used by the citizen chat (live) and by the officer screen (preview = true: what citizens will see).
 */
export default function ServicePanel({ service, office, options, onAsk, onClear, examples = [], preview = false, onClose }) {
  const empty = !service && !office && !options?.length

  return (
    <aside className={`service-panel${preview ? ' preview' : ''}`} aria-label="Your checklist" aria-live="polite">
      <div className="sp-head">
        <h2><PanelIcon name="list" /> {preview ? 'What citizens will see' : 'Your checklist'}</h2>
        <div className="sp-head-actions">
          {!preview && !empty && (
            <>
              <button type="button" className="sp-icon-btn" onClick={() => window.print()} aria-label="Print checklist" title="Print">
                <PanelIcon name="print" />
              </button>
              {onClear && (
                <button type="button" className="sp-icon-btn" onClick={onClear} aria-label="Clear checklist" title="Clear">
                  <PanelIcon name="clear" />
                </button>
              )}
            </>
          )}
          {onClose && (
            <button type="button" className="sp-icon-btn sp-close" onClick={onClose} aria-label="Close checklist">
              <PanelIcon name="close" />
            </button>
          )}
        </div>
      </div>

      <div className="sp-body">
        {empty && (
          <div className="sp-empty">
            <div className="sp-empty-art" aria-hidden="true"><PanelIcon name="list" /></div>
            <h3>{preview ? 'Nothing to preview yet' : 'Your checklist appears here'}</h3>
            <p>{preview ? 'Fill in the record to see the citizen view.'
              : 'Ask about a service and Sahaya lists what to bring, the fee, the form and where to go.'}</p>
            {examples.length > 0 && (
              <div className="sp-examples">
                {examples.map((example) => (
                  <button type="button" key={example.label} onClick={() => onAsk?.(example.text)}>{example.label}</button>
                ))}
              </div>
            )}
          </div>
        )}

        {options?.length > 0 && (
          <section className="sp-options">
            <h3>Which one applies to you?</h3>
            {options.map((option) => (
              <button type="button" key={option.record_id || option.service} onClick={() => onAsk?.(option.service)}>
                <b>{option.service}</b>
                {option.applies_when && <small>{option.applies_when}</small>}
                <PanelIcon name="forward" />
              </button>
            ))}
          </section>
        )}

        {service && <ServiceCard service={service} preview={preview} />}
        {office && <OfficeCard office={office} />}
      </div>
    </aside>
  )
}
