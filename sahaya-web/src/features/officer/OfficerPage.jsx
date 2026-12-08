import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getToken, officerApi, OfficerError, setToken } from './officerApi.js'
import ServicePanel from '../service-panel/ServicePanel.jsx'
import PanelIcon from '../service-panel/PanelIcon.jsx'
import './officer.css'

const LOGO = '/img/sahaya-logo.webp'
const FIELDS = ['service', 'applies_when', 'steps', 'documents', 'fees', 'where_to_apply', 'processing_time', 'office',
  'forms', 'keywords', 'source_title', 'source_url']
const EMPTY = { service: '', applies_when: '', steps: [], documents: [], fees: '', where_to_apply: '', processing_time: '',
  office: '', forms: [], keywords: [], source_title: '', source_url: '' }
const STATUS = {
  approved: { label: 'Approved', className: 'ok' },
  draft: { label: 'Draft', className: 'draft' },
  needs_source: { label: 'Needs source', className: 'missing' },
}
const OFFICIAL = /^https:\/\/([a-z0-9-]+\.)*gov\.lk(\/|$)/i

function pick(record) {
  const out = {}
  for (const key of FIELDS) {
    const value = record?.[key]
    out[key] = Array.isArray(value) ? value.map((v) => (typeof v === 'object' ? { ...v } : v)) : (value ?? (Array.isArray(EMPTY[key]) ? [] : ''))
  }
  return out
}

function payload(fields) {
  const clean = (list) => list.map((v) => v.trim()).filter(Boolean)
  return {
    ...fields,
    steps: clean(fields.steps),
    documents: clean(fields.documents),
    keywords: clean(fields.keywords),
    forms: fields.forms.filter((f) => f.name.trim() || f.url.trim()).map((f) => ({ name: f.name.trim(), number: f.number?.trim() || null, url: f.url.trim() })),
  }
}

function same(a, b) {
  return JSON.stringify(payload(a)) === JSON.stringify(payload(b))
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}

/* ---------------------------------------------------------------------------------------------- sign in */
function SignIn({ onSignedIn }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [enabled, setEnabled] = useState(true)

  useEffect(() => { officerApi.status().then((s) => setEnabled(s.enabled)).catch(() => {}) }, [])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { token } = await officerApi.login(password)
      setToken(token)
      onSignedIn()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="officer-signin">
      <form className="signin-card" onSubmit={submit}>
        <img src={LOGO} alt="" />
        <p className="o-eyebrow">Sahaya</p>
        <h1>Officer console</h1>
        <p className="o-lede">Review, update and approve the service information Sahaya gives to citizens.</p>
        {enabled ? (
          <>
            <label htmlFor="officer-password">Password</label>
            <input id="officer-password" type="password" autoComplete="current-password" autoFocus value={password}
              onChange={(e) => setPassword(e.target.value)} />
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="btn primary" type="submit" disabled={!password || busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
          </>
        ) : (
          <p className="form-error" role="alert">The officer console is switched off. Set <code>OFFICER_PASSWORD</code> in the API’s <code>.env</code> and restart it.</p>
        )}
        <a className="back-link" href="/">← Back to Sahaya</a>
      </form>
    </main>
  )
}

/* ---------------------------------------------------------------------------------------------- editors */
function ListEditor({ label, hint, items, onChange, placeholder, numbered }) {
  const update = (index, value) => onChange(items.map((item, i) => (i === index ? value : item)))
  const move = (index, delta) => {
    const next = [...items]
    const [item] = next.splice(index, 1)
    next.splice(index + delta, 0, item)
    onChange(next)
  }
  return (
    <fieldset className="field list-field">
      <legend>{label}</legend>
      {hint && <p className="o-hint">{hint}</p>}
      <ol className={numbered ? 'numbered' : ''}>
        {items.map((item, index) => (
          <li key={index}>
            <textarea rows="1" value={item} placeholder={placeholder} aria-label={`${label} ${index + 1}`}
              onChange={(e) => update(index, e.target.value)} />
            <div className="row-actions">
              <button type="button" onClick={() => move(index, -1)} disabled={index === 0} aria-label="Move up"><PanelIcon name="up" /></button>
              <button type="button" onClick={() => move(index, 1)} disabled={index === items.length - 1} aria-label="Move down"><PanelIcon name="down" /></button>
              <button type="button" onClick={() => onChange(items.filter((_, i) => i !== index))} aria-label="Remove"><PanelIcon name="close" /></button>
            </div>
          </li>
        ))}
      </ol>
      <button type="button" className="btn ghost small" onClick={() => onChange([...items, ''])}><PanelIcon name="plus" /> Add</button>
    </fieldset>
  )
}

function FormsEditor({ forms, onChange }) {
  const update = (index, key, value) => onChange(forms.map((f, i) => (i === index ? { ...f, [key]: value } : f)))
  return (
    <fieldset className="field list-field">
      <legend>Official forms</legend>
      <p className="o-hint">Only links on official <b>.gov.lk</b> websites (https) are accepted — Sahaya sends these PDFs to citizens.</p>
      {forms.map((form, index) => {
        const bad = form.url && !OFFICIAL.test(form.url)
        return (
          <div className="form-row" key={index}>
            <input value={form.name} placeholder="Form name" aria-label="Form name" onChange={(e) => update(index, 'name', e.target.value)} />
            <input className="narrow" value={form.number || ''} placeholder="No." aria-label="Form number" onChange={(e) => update(index, 'number', e.target.value)} />
            <input className={bad ? 'invalid' : ''} value={form.url} placeholder="https://….gov.lk/…pdf" aria-label="Form link"
              aria-invalid={bad || undefined} onChange={(e) => update(index, 'url', e.target.value)} />
            <button type="button" className="icon-btn" onClick={() => onChange(forms.filter((_, i) => i !== index))} aria-label="Remove form"><PanelIcon name="close" /></button>
            {bad && <p className="field-error">Not an official .gov.lk https link.</p>}
          </div>
        )
      })}
      <button type="button" className="btn ghost small" onClick={() => onChange([...forms, { name: '', number: '', url: '' }])}><PanelIcon name="plus" /> Add form</button>
    </fieldset>
  )
}

function Text({ label, hint, value, onChange, multiline, invalid, ...rest }) {
  const Tag = multiline ? 'textarea' : 'input'
  return (
    <label className="field">
      <span>{label}</span>
      {hint && <small className="o-hint">{hint}</small>}
      <Tag value={value || ''} onChange={(e) => onChange(e.target.value)} rows={multiline ? 2 : undefined}
        className={invalid ? 'invalid' : ''} aria-invalid={invalid || undefined} {...rest} />
    </label>
  )
}

/* ---------------------------------------------------------------------------------------------- notice dialog */
function NoticeDialog({ onClose, onDraft }) {
  const [image, setImage] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const dialog = useRef(null)

  useEffect(() => { dialog.current?.showModal() }, [])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const draft = await officerApi.draftFromNotice({ image_base64: image?.data || null, text: text.trim() || null })
      onDraft(draft)
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  async function choose(file) {
    if (!file) return setImage(null)
    if (file.size > 5 * 1024 * 1024) return setError('Choose an image of 5 MB or less.')
    setError('')
    setImage({ name: file.name, data: await readFile(file) })
  }

  return (
    <dialog ref={dialog} className="notice-dialog" onClose={onClose} aria-labelledby="notice-title">
      <form onSubmit={submit}>
        <h2 id="notice-title"><PanelIcon name="camera" /> New record from a notice</h2>
        <p className="o-hint">Take a photo of an official notice or paste its text. Sahaya drafts the record; nothing is saved until you check it, add the official source link and press Save.</p>
        <label className={`drop${image ? ' has' : ''}`}>
          <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(e) => choose(e.target.files?.[0])} />
          {image ? <img src={image.data} alt="Notice preview" /> : <span><PanelIcon name="camera" /> Choose or take a photo (JPEG, PNG, WebP, up to 5 MB)</span>}
        </label>
        <label className="field">
          <span>…or paste the notice text</span>
          <textarea rows="5" value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste the text of the notice (any language)" />
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="dialog-actions">
          <button type="button" className="btn ghost" onClick={() => dialog.current?.close()}>Cancel</button>
          <button type="submit" className="btn primary" disabled={busy || (!image && !text.trim())}>{busy ? 'Reading the notice…' : 'Draft record'}</button>
        </div>
      </form>
    </dialog>
  )
}

/* ---------------------------------------------------------------------------------------------- test search */
function SearchTester({ recordId }) {
  const [query, setQuery] = useState('')
  const [lang, setLang] = useState('en')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)

  async function run(event) {
    event.preventDefault()
    setBusy(true)
    try { setResult(await officerApi.testSearch(query, lang)) } catch (e) { setResult({ error: e.message }) } finally { setBusy(false) }
  }

  let verdict = null
  if (result?.error) verdict = <p className="verdict bad">{result.error}</p>
  else if (result?.options) {
    const hit = result.options.some((o) => o.record_id === recordId)
    verdict = <p className={`verdict ${hit ? 'warn' : 'bad'}`}>Sahaya asks which applies: {result.options.map((o) => o.service).join(' / ')}{hit ? ' — this record is one of them.' : ''}</p>
  } else if (result?.found) {
    const hit = result.record_id === recordId
    verdict = <p className={`verdict ${hit ? 'good' : 'bad'}`}>{hit ? '✓ Citizens asking this get this record.' : `Finds a different record: ${result.service}`}</p>
  } else if (result) verdict = <p className="verdict bad">Nothing found for this question{result.service ? ` (closest: ${result.service})` : ''}.</p>

  return (
    <form className="tester" onSubmit={run}>
      <h3><PanelIcon name="search" /> Can citizens find it?</h3>
      <div className="tester-row">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask like a citizen, e.g. “mage ID eka nathi una”" aria-label="Test question" />
        <select value={lang} onChange={(e) => setLang(e.target.value)} aria-label="Language">
          <option value="en">EN</option><option value="si">සිං</option><option value="ta">தமி</option>
        </select>
        <button className="btn" type="submit" disabled={busy || query.trim().length < 2}>{busy ? '…' : 'Test'}</button>
      </div>
      {verdict}
    </form>
  )
}

/* ---------------------------------------------------------------------------------------------- page */
export default function OfficerPage() {
  const [signedIn, setSignedIn] = useState(Boolean(getToken()))
  const [records, setRecords] = useState([])
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState(null)        // record id, or 'new'
  const [record, setRecord] = useState(null)            // saved record
  const [fields, setFields] = useState(EMPTY)
  const [toast, setToast] = useState(null)
  const [busy, setBusy] = useState(false)
  const [noticeOpen, setNoticeOpen] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)   // the citizen preview on smaller screens
  const dirty = selected === 'new' ? !same(fields, EMPTY) : record ? !same(fields, pick(record)) : false

  const fail = useCallback((e) => {
    if (e instanceof OfficerError && e.status === 401) { setToken(null); setSignedIn(false); return }
    setToast({ kind: 'bad', text: e.message })
  }, [])

  const load = useCallback(async () => {
    try { setRecords(await officerApi.records()) } catch (e) { fail(e) }
  }, [fail])

  useEffect(() => { if (signedIn) load() }, [signedIn, load])
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 4200)
    return () => clearTimeout(t)
  }, [toast])
  useEffect(() => {
    const warn = (event) => { if (dirty) { event.preventDefault(); event.returnValue = '' } }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const confirmLeave = () => !dirty || window.confirm('You have unsaved changes. Leave without saving?')

  async function open(id) {
    if (id === selected || !confirmLeave()) return
    try {
      const full = await officerApi.record(id)
      setSelected(id)
      setRecord(full)
      setFields(pick(full))
    } catch (e) { fail(e) }
  }

  function backToList() {
    if (!confirmLeave()) return
    setSelected(null)
    setRecord(null)
    setFields(EMPTY)
    setPreviewOpen(false)
  }

  function startNew(draft) {
    if (!confirmLeave()) return
    setSelected('new')
    setRecord(null)
    setFields(draft ? pick({ ...EMPTY, ...draft }) : EMPTY)
  }

  async function save() {
    setBusy(true)
    try {
      const saved = selected === 'new' ? await officerApi.create(payload(fields)) : await officerApi.save(selected, payload(fields))
      setSelected(saved.id)
      setRecord(saved)
      setFields(pick(saved))
      await load()
      setToast({ kind: 'good', text: saved.status === 'approved' ? 'Saved.' : 'Saved. Check it, then approve it so citizens get it as approved.' })
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  async function setApproval(approve) {
    setBusy(true)
    try {
      const saved = approve ? await officerApi.approve(selected) : await officerApi.unapprove(selected)
      setRecord(saved)
      setFields(pick(saved))
      await load()
      setToast({ kind: 'good', text: approve ? 'Approved — citizens now see “Approved by Sahaya officer”.' : 'Sent back to draft.' })
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    return records.filter((r) => (filter === 'all' || r.status === filter)
      && (!q || r.service.toLowerCase().includes(q) || r.id.includes(q)))
  }, [records, filter, query])
  const counts = useMemo(() => records.reduce((acc, r) => ({ ...acc, [r.status]: (acc[r.status] || 0) + 1 }), {}), [records])

  if (!signedIn) return <SignIn onSignedIn={() => setSignedIn(true)} />

  const set = (key) => (value) => setFields((previous) => ({ ...previous, [key]: value }))
  const status = record?.status
  const preview = (fields.service || fields.documents.length) ? {
    ...payload(fields),
    record_id: selected,
    approval: status === 'approved' && !dirty ? 'Approved by Sahaya officer' : undefined,
  } : null
  const badSource = fields.source_url && !/^https?:\/\//i.test(fields.source_url)

  return (
    <div className={`officer${selected ? ' has-record' : ''}${previewOpen ? ' preview-open' : ''}`}>
      <header className="officer-header">
        <img src={LOGO} alt="" />
        <div><h1>Sahaya</h1><small>Officer console</small></div>
        <a className="btn ghost light chat-link" href="/assistant" target="_blank" rel="noopener">Open citizen chat</a>
        <button type="button" className="btn ghost light" onClick={() => { if (confirmLeave()) { setToken(null); setSignedIn(false) } }}>
          <PanelIcon name="logout" /> Sign out
        </button>
      </header>

      <div className="officer-body">
        <nav className="records" aria-label="Service records">
          <div className="records-actions">
            <button type="button" className="btn primary" onClick={() => startNew()}><PanelIcon name="plus" /> New record</button>
            <button type="button" className="btn" onClick={() => confirmLeave() && setNoticeOpen(true)}><PanelIcon name="camera" /> From notice</button>
          </div>
          <input className="records-search" type="search" placeholder="Search records" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search records" />
          <div className="filters" role="group" aria-label="Filter by status">
            {[['all', `All ${records.length}`], ['approved', `Approved ${counts.approved || 0}`], ['draft', `Draft ${counts.draft || 0}`], ['needs_source', `Needs source ${counts.needs_source || 0}`]].map(([key, label]) => (
              <button type="button" key={key} className={filter === key ? 'on' : ''} aria-pressed={filter === key} onClick={() => setFilter(key)}>{label}</button>
            ))}
          </div>
          <ul>
            {visible.map((r) => (
              <li key={r.id}>
                <button type="button" className={selected === r.id ? 'on' : ''} onClick={() => open(r.id)} aria-current={selected === r.id || undefined}>
                  <b>{r.service}</b>
                  <span className="meta">
                    <span className={`status ${STATUS[r.status]?.className}`}>{STATUS[r.status]?.label || r.status}</span>
                    {r.verified_on && <span>✓ {r.verified_on}</span>}
                  </span>
                </button>
              </li>
            ))}
            {visible.length === 0 && <li className="none">No records match.</li>}
          </ul>
        </nav>

        <section className="editor" aria-label="Record editor">
          {!selected ? (
            <div className="editor-empty">
              <PanelIcon name="edit" />
              <h2>Choose a record to review</h2>
              <p>Or add a new one — type it in, or draft it from a photo of an official notice.</p>
            </div>
          ) : (
            <>
              <button type="button" className="back-to-list" onClick={backToList}><PanelIcon name="back" /> All records</button>
              <div className="editor-top">
                <div>
                  <span className={`status ${STATUS[status]?.className || 'draft'}`}>{selected === 'new' ? 'New — not saved' : STATUS[status]?.label}</span>
                  {dirty && <span className="unsaved">Unsaved changes</span>}
                  <h2>{fields.service || 'Untitled service'}</h2>
                  {record?.verified_on && status === 'approved' && <p className="o-hint">Approved by Sahaya officer on {record.verified_on}</p>}
                </div>
                <div className="editor-actions">
                  <button type="button" className="btn preview-toggle" onClick={() => setPreviewOpen(true)}><PanelIcon name="eye" /> Preview</button>
                  <button type="button" className="btn primary" onClick={save} disabled={busy || !dirty || fields.service.trim().length < 3}>Save</button>
                  {selected !== 'new' && (status === 'approved'
                    ? <button type="button" className="btn" onClick={() => setApproval(false)} disabled={busy}>Unapprove</button>
                    : <button type="button" className="btn approve" onClick={() => setApproval(true)} disabled={busy || dirty || !fields.source_url}
                      title={dirty ? 'Save first' : !fields.source_url ? 'Add the official source link first' : ''}><PanelIcon name="shield" /> Approve</button>)}
                </div>
              </div>
              {status === 'approved' && <p className="o-note">Editing an approved record sends it back to draft until it is approved again.</p>}

              <div className="editor-grid">
                <Text label="Service name" value={fields.service} onChange={set('service')} placeholder="e.g. Replace a lost NIC" />
                <Text label="Who it is for" value={fields.applies_when} onChange={set('applies_when')} multiline placeholder="When this service applies" />
                <ListEditor label="Documents to bring" items={fields.documents} onChange={set('documents')} placeholder="Document" />
                <ListEditor label="Steps" items={fields.steps} onChange={set('steps')} placeholder="Step" numbered />
                <Text label="Fees" value={fields.fees} onChange={set('fees')} multiline placeholder="Exactly as the official source says" />
                <Text label="Processing time" value={fields.processing_time} onChange={set('processing_time')} multiline />
                <Text label="Where to apply" value={fields.where_to_apply} onChange={set('where_to_apply')} multiline />
                <Text label="Responsible office" value={fields.office} onChange={set('office')} />
                <FormsEditor forms={fields.forms} onChange={set('forms')} />
                <ListEditor label="Search words" hint="Words citizens may use, incl. Singlish / Tanglish (e.g. “ID eka”, “adaiyala attai”)." items={fields.keywords} onChange={set('keywords')} placeholder="Keyword" />
                <Text label="Source title" value={fields.source_title} onChange={set('source_title')} placeholder="e.g. Department for Registration of Persons — Obtaining the NIC" />
                <Text label="Official source link" value={fields.source_url} onChange={set('source_url')} invalid={badSource}
                  hint="The official page this record was checked against. Needed before approval." placeholder="https://…" />
              </div>

              {selected !== 'new' && <SearchTester recordId={selected} />}
            </>
          )}
        </section>

        <div className="preview-slot">
          <ServicePanel service={preview} preview onClose={() => setPreviewOpen(false)} />
        </div>
        {previewOpen && <button type="button" className="preview-scrim" aria-label="Close preview" onClick={() => setPreviewOpen(false)} />}
      </div>

      {noticeOpen && <NoticeDialog onClose={() => setNoticeOpen(false)} onDraft={(draft) => {
        setNoticeOpen(false)
        startNew(draft)
        setToast({ kind: 'good', text: 'Draft ready. Check every field and add the official source link, then Save.' })
      }} />}
      {toast && <div className={`toast ${toast.kind}`} role="status">{toast.text}</div>}
    </div>
  )
}
