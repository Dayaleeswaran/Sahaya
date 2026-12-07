function ReadinessGroup({ status, entries }) {
  return (
    <section className="vision-result-group">
      <h4 className={`vision-status-${status.toLowerCase()}`}>{status}</h4>
      {entries.length ? (
        <ul>
          {entries.map((entry, index) => (
            <li key={index}>
              {typeof entry === 'string' ? entry : (
                <>
                  {entry.document}
                  {entry.reason && <small>{entry.reason}</small>}
                </>
              )}
            </li>
          ))}
        </ul>
      ) : <p>None</p>}
    </section>
  )
}

export default function DocumentResult({ result, resultRef }) {
  return (
    <section className="vision-result" tabIndex={-1} ref={resultRef} aria-labelledby="vision-result-title">
      {result.mode === 'letter' && (
        <>
          <h3 id="vision-result-title">Letter explanation</h3>
          <dl>
            <dt>Summary</dt><dd>{result.data.summary}</dd>
            <dt>Deadline</dt><dd>{result.data.deadline}</dd>
            <dt>Next step</dt><dd>{result.data.action}</dd>
          </dl>
          {result.data.quote && <blockquote>{result.data.quote}</blockquote>}
        </>
      )}
      {result.mode === 'check' && (
        <>
          <h3 id="vision-result-title">Document readiness</h3>
          <ReadinessGroup status="Present" entries={result.data.present} />
          <ReadinessGroup status="Retake" entries={result.data.retake} />
          <ReadinessGroup status="Missing" entries={result.data.missing} />
          {result.data.warnings?.length > 0 && (
            <section className="vision-result-group">
              <h4>Things to check</h4>
              <ul>{result.data.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
            </section>
          )}
          {result.data.disclaimer && <p className="vision-subtle">{result.data.disclaimer}</p>}
        </>
      )}
      {result.mode === 'prefill' && (
        <>
          <h3 id="vision-result-title">{result.filled ? 'Filled form' : 'Review sheet'}</h3>
          <p>{result.filled
            ? 'Review the details and follow the issuing office’s instructions before submitting.'
            : 'Use this sheet to review your details before transferring them to the official form.'}</p>
          <a className="vision-download" href={result.url} download={result.filename}>Download PDF</a>
        </>
      )}
    </section>
  )
}
