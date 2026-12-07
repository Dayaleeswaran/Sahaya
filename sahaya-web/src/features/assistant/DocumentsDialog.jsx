import { useEffect, useRef, useState } from 'react'
import DocumentResult from './DocumentResult.jsx'
import { analyzeImages, createFormPdf, getVisionOptions } from './visionApi.js'
import './vision.css'

const IMAGE_TYPES = 'image/jpeg,image/png,image/webp'
const LANGUAGES = [
  { id: 'en', label: 'English' },
  { id: 'si', label: 'සිංහල' },
  { id: 'ta', label: 'தமிழ்' },
]
const TOOLS = [
  { id: 'letter', label: 'Explain a letter', submit: 'Explain letter' },
  { id: 'check', label: 'Check documents', submit: 'Check documents' },
  { id: 'prefill', label: 'Prepare a form', submit: 'Create PDF' },
]

function formatMiB(bytes) {
  return `${Number((bytes / (1024 * 1024)).toFixed(1))} MB`
}

export default function DocumentsDialog({ onClose }) {
  const dialogRef = useRef(null)
  const requestRef = useRef(null)
  const resultRef = useRef(null)
  const [options, setOptions] = useState(null)
  const [optionsError, setOptionsError] = useState('')
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [mode, setMode] = useState('letter')
  const [language, setLanguage] = useState('en')
  const [serviceId, setServiceId] = useState('')
  const [files, setFiles] = useState([])
  const [fields, setFields] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  const isForm = mode === 'prefill'
  const requiresService = mode !== 'letter'
  const serviceOptions = isForm ? options?.forms ?? [] : options?.services ?? []
  const selectedForm = isForm ? serviceOptions.find((entry) => entry.id === serviceId) : null
  const pdfUrl = result?.url
  const selectedTool = TOOLS.find((tool) => tool.id === mode)
  const maxFiles = mode === 'letter' ? 1 : options?.max_files ?? 1
  const readyToSubmit = options && (!requiresService || serviceId) &&
    (isForm ? Object.values(fields).some((value) => value.trim()) : files.length > 0)

  useEffect(() => {
    dialogRef.current.showModal()
    return () => requestRef.current?.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    getVisionOptions(controller.signal).then(setOptions).catch(() => {
      if (!controller.signal.aborted) setOptionsError('Couldn’t load the document tools. Try again.')
    })
    return () => controller.abort()
  }, [loadAttempt])

  useEffect(() => {
    if (result) resultRef.current?.focus()
  }, [result])

  useEffect(() => () => {
    if (pdfUrl) URL.revokeObjectURL(pdfUrl)
  }, [pdfUrl])

  function selectTool(nextMode) {
    setMode(nextMode)
    setServiceId('')
    setFiles([])
    setFields({})
    setError('')
    setResult(null)
  }

  function selectFiles(event) {
    const added = Array.from(event.currentTarget.files)
    event.currentTarget.value = ''
    if (added.length === 0) return

    const next = maxFiles === 1 ? added : [...files, ...added]
    setError('')
    setResult(null)
    if (next.length > maxFiles) {
      setError(`Choose ${maxFiles === 1 ? 'one image' : `up to ${maxFiles} images`}.`)
      return
    }
    if (added.some((file) => file.type && !IMAGE_TYPES.split(',').includes(file.type))) {
      setError('Choose JPEG, PNG, or WebP images.')
      return
    }
    if (added.some((file) => file.size > options.max_file_bytes)) {
      setError(`Each image must be ${formatMiB(options.max_file_bytes)} or smaller.`)
      return
    }
    setFiles(next)
  }

  async function submit(event) {
    event.preventDefault()
    if (!readyToSubmit || requestRef.current) return

    const controller = new AbortController()
    requestRef.current = controller
    setSubmitting(true)
    setError('')
    setResult(null)
    try {
      if (isForm) {
        const values = Object.fromEntries(
          Object.entries(fields).map(([key, value]) => [key, value.trim()]).filter(([, value]) => value),
        )
        const { blob, filled, filename } = await createFormPdf(serviceId, values, controller.signal)
        if (!controller.signal.aborted) setResult({ mode, filled, filename, url: URL.createObjectURL(blob) })
      } else {
        const data = await analyzeImages(mode, files, language, serviceId, controller.signal)
        if (!controller.signal.aborted) setResult({ mode, data })
      }
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure.message)
    } finally {
      requestRef.current = null
      if (!controller.signal.aborted) setSubmitting(false)
    }
  }

  return (
    <dialog className="vision-dialog" aria-labelledby="vision-title" ref={dialogRef} onClose={onClose}>
      <div className="vision-heading">
        <h2 id="vision-title">Documents</h2>
        <button className="vision-close" type="button" onClick={() => dialogRef.current.close()} autoFocus>
          Close
        </button>
      </div>

      {optionsError ? (
        <div className="vision-load-error">
          <p className="vision-error" role="alert">{optionsError}</p>
          <button type="button" className="vision-secondary" onClick={() => {
            setOptionsError('')
            setLoadAttempt((attempt) => attempt + 1)
          }}>Retry</button>
        </div>
      ) : options ? (
        <form className="vision-form" autoComplete="off" onSubmit={submit}>
          <fieldset disabled={submitting}>
            <label htmlFor="vision-tool">What do you need help with?</label>
            <select id="vision-tool" value={mode} onChange={(event) => selectTool(event.target.value)}>
              {TOOLS.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
            </select>
            {requiresService && (
              <>
                <label htmlFor="vision-service">{isForm ? 'Form' : 'Service'}</label>
                <select id="vision-service" required value={serviceId} onChange={(event) => {
                  setServiceId(event.target.value)
                  setFields({})
                  setResult(null)
                  setError('')
                }}>
                  <option value="">{isForm ? 'Choose a form' : 'Choose a service'}</option>
                  {serviceOptions.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
                </select>
              </>
            )}
            {isForm ? selectedForm && (
              <>
                <p className="vision-subtle">{selectedForm.template_available
                  ? 'Enter the details you want filled in. You can leave other fields blank.'
                  : 'The official template is unavailable. Sahaya can create a review sheet with your details.'}</p>
                <div className="vision-fields">
                  {selectedForm.fields.map(({ id, label }) => (
                    <label key={id} className="vision-field">
                      {label}
                      <input type="text" value={fields[id] ?? ''} onChange={(event) => {
                        const { value } = event.target
                        setFields((previous) => ({ ...previous, [id]: value }))
                        setResult(null)
                      }} />
                    </label>
                  ))}
                </div>
              </>
            ) : (
              <>
                <label htmlFor="vision-language">Reply language</label>
                <select id="vision-language" value={language} onChange={(event) => {
                  setLanguage(event.target.value)
                  setResult(null)
                }}>
                  {LANGUAGES.map(({ id, label }) => <option key={id} value={id} lang={id}>{label}</option>)}
                </select>
                <label htmlFor="vision-images">{mode === 'letter' ? 'Letter photo' : 'Document photos'}</label>
                <p className="vision-subtle" id="vision-file-limits">
                  {maxFiles === 1 ? 'One image' : `Up to ${maxFiles} images`} · JPEG, PNG, or WebP ·
                  {' '}{formatMiB(options.max_file_bytes)} per image
                </p>
                <input id="vision-images" type="file" accept={IMAGE_TYPES} multiple={maxFiles > 1}
                  aria-describedby="vision-file-limits" onChange={selectFiles} />
                {files.length > 0 && (
                  <ul className="vision-files" aria-label="Selected images">
                    {files.map((file, index) => (
                      <li key={index}>
                        <span>{file.name}</span>
                        <button type="button" className="vision-secondary" aria-label={`Remove ${file.name}`} onClick={() => {
                          setFiles((previous) => previous.filter((_, position) => position !== index))
                          setError('')
                          setResult(null)
                        }}>Remove</button>
                      </li>
                    ))}
                  </ul>
                )}
                <p className="vision-subtle">Your photos are sent for analysis. Share only what’s needed for this request.</p>
              </>
            )}
          </fieldset>
          {error && <p className="vision-error" role="alert">{error}</p>}
          <button type="submit" className="vision-submit" disabled={submitting || !readyToSubmit}>
            {submitting ? 'Working…' : selectedTool.submit}
          </button>
          {submitting && <p className="vision-subtle" role="status">Sahaya is processing your request.</p>}
        </form>
      ) : <p className="vision-subtle" role="status">Loading document tools…</p>}
      {result && <DocumentResult result={result} resultRef={resultRef} />}
    </dialog>
  )
}
