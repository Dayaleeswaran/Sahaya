const Phone = () => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z" />
  </svg>
)

const Icon = ({ children }) => (
  <div className="ico"><svg viewBox="0 0 24 24" aria-hidden="true">{children}</svg></div>
)

const steps = [
  { n: '01 / ASK', t: 'Call or chat', d: 'Speak in Sinhala, Tamil or English, or type the way you normally do. No app or account needed.',
    i: <><path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8l-4 3v-3H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z" /><path d="M8 11h.01M12 11h.01M16 11h.01" /></> },
  { n: '02 / PREPARE', t: 'Check your papers', d: 'Get the exact checklist, photograph your documents and see what is ready, unclear or missing.',
    i: <><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5" /><path d="m9 14 2 2 4-4" /></> },
  { n: '03 / VISIT', t: 'Go with confidence', d: 'Arrive with a pre-filled official form and everything the office will ask for.',
    i: <><path d="M6 21V11c0-3.5 3-6 6-8 3 2 6 4.5 6 8v10" /><path d="M3 21h18" /><path d="M10 21v-5a2 2 0 0 1 4 0v5" /></> },
]

const services = [
  { t: 'NIC replacement', d: 'Lost or damaged national identity card.', l: ['Required documents', 'Fees and where to pay', 'Pre-filled application'] },
  { t: 'Birth certificate copy', d: 'A certified copy for school, work or travel.', l: ['Which office to visit', 'Details you will need', 'Pre-filled request form'] },
  { t: 'Business registration', d: 'Register a sole proprietorship or partnership.', l: ['Step-by-step checklist', 'Name and address rules', 'Pre-filled registration'] },
]

const docs = [
  { t: 'Document check', d: 'See what is present, what needs a retake and what is missing.',
    i: <><path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" /></> },
  { t: 'Explain my letter', d: 'The meaning, the deadline and what to do next, read out or written down.',
    i: <><path d="M3 7l9 6 9-6" /><rect x="3" y="5" width="18" height="14" rx="2" /></> },
  { t: 'Real-form pre-fill', d: 'Your details printed on the actual official form, ready to sign.',
    i: <><path d="M5 3h10l4 4v14H5z" /><path d="M8 11h8M8 15h8M8 7h4" /></> },
]

export default function Home({ homeRef, entered }) {
  return (
    <div id="home" ref={homeRef} aria-hidden={!entered}>
      <header className="top">
        <div className="wrap nav">
          <a className="brand" href="#top"><img src="/img/sahaya-logo.webp" alt="" />Sahaya</a>
          <nav className="links" aria-label="Main">
            <a href="#how">How it works</a><a href="#services">Services</a>
            <a href="#documents">Documents</a><a href="#languages">Languages</a>
          </nav>
          <a className="btn btn-primary" href="/assistant?mode=call"><Phone />Call Sahaya</a>
        </div>
      </header>

      <main id="top">
        <div className="hero">
          <div className="wrap">
            <img className="logo" src="/img/sahaya-logo.webp"
                 alt="Sahaya logo: welcoming hands around the island of Sri Lanka and an open doorway" />
            <span className="eyebrow">Public services, made simple</span>
            <h1>Ask before you go.<br /><em>Leave home ready.</em></h1>
            <p className="lede">A voice-first guide to Sri Lankan government services. Call or chat in your own
              language, check your papers and get the real form ready, so one office trip is enough.</p>
            <div className="cta">
              <a className="btn btn-primary" href="/assistant?mode=call"><Phone />Call Sahaya</a>
              <a className="btn btn-ghost" href="/assistant">Chat in your language</a>
            </div>
            <div className="langs" aria-label="Languages">
              <span className="chip si">සිංහල</span><span className="chip ta">தமிழ்</span>
              <span className="chip">English</span><span className="chip">Singlish</span><span className="chip">Tanglish</span>
            </div>
          </div>
        </div>

        <section id="how">
          <div className="wrap">
            <div className="kicker">How it works</div>
            <h2>Three steps, one trip.</h2>
            <p className="sub">Sahaya answers only from official government documents, so you know what to bring before you leave home.</p>
            <div className="grid3">
              {steps.map((s) => (
                <article className="card" key={s.n}>
                  <Icon>{s.i}</Icon>
                  <div className="num">{s.n}</div><h3>{s.t}</h3><p>{s.d}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="services" className="services" style={{ paddingTop: 0 }}>
          <div className="wrap">
            <div className="kicker">First services</div>
            <h2>Start with the journeys people take most.</h2>
            <div className="grid3">
              {services.map((s) => (
                <article className="card" key={s.t}>
                  <span className="tag">Pilot</span>
                  <h3>{s.t}</h3><p>{s.d}</p>
                  <ul>{s.l.map((x) => <li key={x}>{x}</li>)}</ul>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="documents" style={{ paddingTop: 0 }}>
          <div className="wrap">
            <div className="band">
              <div className="kicker">Show it a document</div>
              <h2>Point your camera. Sahaya explains.</h2>
              <p className="sub">Photograph your papers or an official letter and get a plain-language answer in your language.</p>
              <div className="grid3">
                {docs.map((s) => (
                  <article className="card" key={s.t}><Icon>{s.i}</Icon><h3>{s.t}</h3><p>{s.d}</p></article>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="languages" style={{ paddingTop: 0 }}>
          <div className="wrap ask">
            <div>
              <div className="kicker">Your language, your way</div>
              <h2>Ask it the way you speak.</h2>
              <p className="sub">Sahaya understands Sinhala, Tamil and English, and code-mixed Singlish and Tanglish, and
                replies in the same style, with its sources.</p>
            </div>
            <div className="bubbles">
              <div className="bubble"><b>SINGLISH</b>mage NIC eka nathi una, mokada karanna one?</div>
              <div className="bubble"><b>TANGLISH</b>en NIC kaanom, enna pannanum?</div>
              <div className="bubble"><b>ENGLISH</b>I lost my NIC. What should I do?</div>
              <div className="bubble reply"><b>SAHAYA</b>Here is your checklist for an NIC replacement, with the official source for each item.</div>
            </div>
          </div>
        </section>
      </main>

      <footer>
        <div className="wrap">
          <p className="quote">Access to public services should begin with <em>the ability to ask.</em></p>
          <p className="note">Sahaya · Track 1: Government Digitalisation · Prototype in development, information shown is illustrative.</p>
        </div>
      </footer>
    </div>
  )
}
