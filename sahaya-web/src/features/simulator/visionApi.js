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
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ service_id: serviceId, fields }),
    signal,
  })
  if (!response.headers.get('Content-Type')?.includes('application/pdf')) {
    throw new Error('Sahaya did not return a PDF. Try again.')
  }
  const filled = response.headers.get('X-Sahaya-PDF-Kind') === 'filled-form'
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const filename = /filename="?([a-z\d_-]+\.pdf)"?/i.exec(disposition)?.[1]
  return {
    blob: await response.blob(),
    filled,
    filename: filename ?? (filled ? 'filled-form.pdf' : 'review-sheet.pdf'),
  }
}
