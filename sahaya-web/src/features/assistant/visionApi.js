async function request(path, options) {
  const response = await fetch(`/api/vision/${path}`, options)
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'Sahaya could not process this request. Try again.')
  }
  return response
}

export async function getVisionOptions(signal) {
  return (await request('options', { signal })).json()
}

export async function analyzeImages(mode, files, language, serviceId, signal) {
  const body = new FormData()
  for (const file of files) body.append('images', file)
  body.append('lang', language)
  if (mode === 'check') body.append('service_id', serviceId)
  return (await request(mode, { method: 'POST', body, signal })).json()
}

export async function createFormPdf(serviceId, fields, signal) {
  const response = await request('prefill', {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify({ service_id: serviceId, fields }),
    signal,
  })
  const { pdf, kind, filename } = await response.json()
  if (typeof pdf !== 'string' || !pdf || !['filled-form', 'review-sheet'].includes(kind)) {
    throw new Error('Sahaya did not return a PDF. Try again.')
  }
  const filled = kind === 'filled-form'
  const bytes = Uint8Array.from(atob(pdf), (character) => character.charCodeAt(0))
  return {
    blob: new Blob([bytes], { type: 'application/pdf' }),
    filled,
    filename: /^[a-z\d_-]+\.pdf$/i.test(filename) ? filename : `${kind}.pdf`,
  }
}
