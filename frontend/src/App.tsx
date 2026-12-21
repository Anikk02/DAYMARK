import { FormEvent, useEffect, useState } from 'react';
import { clearConversation, createPlan, PlanRequest, PlanResponse, reverseGeocode } from './api/client';

type Criteria = Omit<PlanRequest, 'conversation_id' | 'message' | 'locale'>;
type Turn = { role: string; text: string; created_at: string; criteria?: Criteria | null };
const api = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';
const SESSION_KEY = 'what-can-i-do-conversation-id';
const money = (value: number, currency: string) => new Intl.NumberFormat(undefined, { style: 'currency', currency, maximumFractionDigits: 0 }).format(value);

export default function App() {
  const [location, setLocation] = useState('');
  const [coordinates, setCoordinates] = useState<{ latitude: number; longitude: number }>();
  const [locationBusy, setLocationBusy] = useState(false);
  const [locationFound, setLocationFound] = useState(false);
  const [interests, setInterests] = useState('');
  const [time, setTime] = useState(180);
  const [budget, setBudget] = useState('');
  const [groupSize, setGroupSize] = useState(1);
  const [pace, setPace] = useState<PlanRequest['pace']>('balanced');
  const [setting, setSetting] = useState<Criteria['setting']>('any');
  const [accessibility, setAccessibility] = useState('');
  const [travelMode, setTravelMode] = useState<Criteria['travel_mode']>('WALK');
  const [plan, setPlan] = useState<PlanResponse>();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [conversationId, setConversationId] = useState<string>(() => localStorage.getItem(SESSION_KEY) ?? '');

  useEffect(() => {
    if (!busy) return;
    const timer = window.setInterval(() => setLoadingStep(step => (step + 1) % 3), 1700);
    return () => window.clearInterval(timer);
  }, [busy]);

  useEffect(() => {
    if (!conversationId) return;
    fetch(`${api}/conversations/${conversationId}`).then(async response => {
      if (!response.ok) throw new Error('Conversation unavailable');
      return response.json();
    }).then(body => setTurns(body.turns ?? [])).catch(() => {
      localStorage.removeItem(SESSION_KEY); setConversationId(''); setTurns([]);
    });
  }, [conversationId]);

  function useMyLocation() {
    if (!window.isSecureContext) { setError('Location requires HTTPS. Open the https:// ngrok forwarding URL, not the http:// address.'); return; }
    if (!navigator.geolocation) { setError('This browser does not support location access. Enter a locality instead.'); return; }
    setError(''); setLocationBusy(true);
    navigator.geolocation.getCurrentPosition(
      async position => {
        const { latitude, longitude } = position.coords;
        setCoordinates({ latitude, longitude });
        setLocation('Current location');
        try {
          const address = await reverseGeocode(latitude, longitude);
          setLocation(address);
          setError('');
        } catch (e) {
          setError(e instanceof Error ? `Location was found, but its address could not be loaded: ${e.message}` : 'Location was found, but its address could not be loaded.');
        } finally {
          setLocationFound(true); setLocationBusy(false);
        }
      },
      failure => {
        setLocationBusy(false); setLocationFound(false);
        const message = failure.code === 1
          ? 'Location permission was blocked. Allow location for this ngrok site in your browser address-bar settings, then click Use my location again.'
          : failure.code === 2
            ? 'Your device could not determine its location. Turn on Location services in Windows and try again, or enter a locality.'
            : 'Location lookup timed out. Check Windows Location services and try again.';
        setError(message);
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 120000 },
    );
  }

  async function submit(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true);
    try {
      const criteria: Criteria = {
        location: location.trim(), latitude: coordinates?.latitude, longitude: coordinates?.longitude,
        radius_m: 5000, available_minutes: time, budget_amount: budget ? Number(budget) : null,
        currency: 'INR', interests: interests.split(',').map(x => x.trim()).filter(Boolean),
        setting, travel_mode: travelMode, group_size: groupSize, pace,
        accessibility_needs: accessibility.split(',').map(x => x.trim()).filter(Boolean),
      };
      const result = await createPlan({ ...criteria, conversation_id: conversationId || undefined, message: interests ? `Interests: ${interests}` : undefined, locale: 'en' });
      setConversationId(result.conversation_id); localStorage.setItem(SESSION_KEY, result.conversation_id);
      setPlan(result);
      setTurns(previous => [...previous, { role: 'user', text: `Plan: ${criteria.location}; interests: ${interests || 'any'}`, created_at: new Date().toISOString(), criteria }]);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (e) { setError(e instanceof Error ? e.message : 'Planning failed. Please try again.'); }
    finally { setBusy(false); }
  }

  function restore(criteria?: Criteria | null) {
    if (!criteria) return;
    setLocation(criteria.location); setCoordinates(criteria.latitude != null && criteria.longitude != null ? { latitude: criteria.latitude, longitude: criteria.longitude } : undefined);
    setInterests(criteria.interests.join(', ')); setTime(criteria.available_minutes);
    setBudget(criteria.budget_amount == null ? '' : String(criteria.budget_amount)); setTravelMode(criteria.travel_mode); setSetting(criteria.setting);
    setGroupSize(criteria.group_size); setPace(criteria.pace); setAccessibility(criteria.accessibility_needs.join(', ')); setPlan(undefined); setError('');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  async function reset() {
    if (conversationId) await clearConversation(conversationId).catch(() => undefined);
    localStorage.removeItem(SESSION_KEY); setConversationId(''); setTurns([]); setPlan(undefined); setError('');
  }

  if (plan) return <main className="plan-page">
    <nav className="plan-nav"><button className="back-button" onClick={() => setPlan(undefined)}>← Edit preferences</button><div className="brand"><span className="brand-icon">✳</span> DAYMARK</div><button className="quiet" onClick={reset}>New plan</button></nav>
    <header className="plan-heading">
      <div className="plan-heading-copy"><div className="eyebrow">A LITTLE MORE LIKE YOU</div><h1>{plan.title}</h1><p>{plan.summary}</p></div>
      <div className="plan-stamp" aria-label={`${plan.stops.length} planned stops`}><span>YOUR DAY</span><strong>{String(plan.stops.length).padStart(2, '0')}</strong><small>thoughtful stops</small><i>✳</i></div>
      <div className="cover-route" aria-hidden="true"><span /><span /><span /><span /></div>
    </header>
    <section className="stats-grid">
      <div className="stat-card"><div className="stat-topline"><span>TIME TO ENJOY</span><i>01</i></div><strong>{plan.total_visit_minutes} <small>min</small></strong><p>At your chosen stops</p></div>
      <div className="stat-card"><div className="stat-topline"><span>TIME IN BETWEEN</span><i>02</i></div><strong>{plan.total_travel_minutes == null ? '—' : `${plan.total_travel_minutes} min`}</strong><p>{plan.total_travel_minutes == null ? 'Route estimate unavailable' : 'Estimated Google Maps travel'}</p></div>
      <div className="stat-card accent-card"><div className="stat-topline"><span>A GENTLE BUDGET GUIDE</span><i>03</i></div><strong>{plan.estimated_total_min == null || plan.estimated_total_max == null ? 'Add a budget' : `${money(plan.estimated_total_min, plan.currency)}–${money(plan.estimated_total_max, plan.currency)}`}</strong><p>{plan.estimated_total_min == null ? 'Set a budget to see a rough range' : 'An estimate, not venue pricing'}</p></div>
    </section>
    <section className="itinerary-section"><div className="section-heading"><div><div className="eyebrow">THE ITINERARY</div><h2>{plan.stops.length} stops, one good day</h2></div><span className="time-pill">{plan.total_visit_minutes + (plan.total_travel_minutes ?? 0)} min total</span></div>
      <div className="timeline">{plan.stops.map((stop, index) => <article className="itinerary-card" key={stop.place_id}><div className="timeline-marker">{String(index + 1).padStart(2, '0')}</div><div className="stop-content"><div className="stop-kicker">STOP {String(index + 1).padStart(2, '0')}<span>·</span>{stop.visit_minutes} MIN VISIT</div><h3>{stop.name}</h3>{stop.address && <p className="stop-address">{stop.address}</p>}<p className="activity">{stop.activity}</p><div className="stop-meta"><div><span className="meta-label">TIME HERE</span><b>{stop.visit_minutes} min</b></div>{stop.travel_minutes_from_previous != null && <div><span className="meta-label">TRAVEL TO STOP</span><b>{stop.travel_minutes_from_previous} min <small>est.</small></b></div>}{stop.estimated_spend_min != null && stop.estimated_spend_max != null && <div><span className="meta-label">SPEND RANGE</span><b>{money(stop.estimated_spend_min, plan.currency)}–{money(stop.estimated_spend_max, plan.currency)}</b></div>}</div>{stop.maps_uri && <a className="map-link" href={stop.maps_uri} target="_blank" rel="noreferrer">Open in Google Maps <span>↗</span></a>}</div></article>)}</div>
    </section>
    {(plan.assumptions.length > 0 || plan.data_caveats.length > 0) && <aside className="plan-notes"><div className="note-symbol">i</div><div><strong>Before you head out</strong>{plan.assumptions.map(note => <p key={note}>{note}</p>)}{plan.data_caveats.map(note => <p key={note}>{note}</p>)}</div></aside>}
    <footer className="plan-footer">Made for a day that feels like yours. <span>DAYMARK / LOCAL PLANS</span></footer>
  </main>;

  if (busy) {
    const messages = [
      { eyebrow: 'LOOKING AROUND', title: 'Finding places nearby', detail: 'Checking places that fit your starting point and interests.' },
      { eyebrow: 'MAKING IT YOURS', title: 'Shaping your outing', detail: 'Balancing your time, pace, group size, and budget.' },
      { eyebrow: 'CONNECTING THE STOPS', title: 'Putting the day in order', detail: 'Preparing an itinerary with activities and travel estimates.' },
    ];
    const active = messages[loadingStep];
    return <main className="transition-page" aria-live="polite" aria-busy="true">
      <div className="transition-brand"><span className="brand-icon">✳</span> DAYMARK</div>
      <section className="transition-card" key={loadingStep}>
        <div className="transition-orbit"><span>✳</span></div>
        <div className="eyebrow">{active.eyebrow}</div>
        <h1>{active.title}</h1>
        <p>{active.detail}</p>
        <div className="transition-track"><span style={{ width: `${((loadingStep + 1) / messages.length) * 100}%` }} /></div>
        <div className="transition-steps">{messages.map((item, index) => <span className={index <= loadingStep ? 'active' : ''} key={item.eyebrow}><i />{item.eyebrow}</span>)}</div>
      </section>
      <p className="transition-footnote">This can take a few moments while nearby places and your plan are prepared.</p>
    </main>;
  }

  const recent = turns.filter(turn => turn.criteria).slice(-5).reverse();
  return <main className="home-page">
    <nav className="home-nav"><div className="brand"><span className="brand-icon">✳</span> DAYMARK</div><span className="nav-note">A LOCAL DAY PLANNER</span></nav>
    <section className="hero"><div className="eyebrow">A BETTER KIND OF OUTING</div><h1>Make room for<br /><em>a good day.</em></h1><p>Tell us what you’re in the mood for. We’ll shape nearby places into a plan with time to linger and a budget that makes sense.</p><div className="hero-details"><span><i>01</i> Start close to you</span><span><i>02</i> Make time for what you love</span><span><i>03</i> Keep the day in balance</span></div></section>
    <section className="form-card"><div className="form-intro"><span className="form-number">✳</span><div><div className="eyebrow">YOUR PERSONAL DAY PLAN</div><h2>Let’s set the scene</h2><p>Share a few details. We’ll take care of the thoughtful part.</p></div><span className="form-progress">ABOUT 1 MIN</span></div>
      <form onSubmit={submit}>
        <section className="form-section"><div className="form-section-heading"><span>01</span><div><h3>Where should the day begin?</h3><p>Choose a neighborhood or start from where you are.</p></div></div><div className="location-row"><label className="field-label">YOUR STARTING POINT<input required value={location} onChange={e => { setLocation(e.target.value); setCoordinates(undefined); setLocationFound(false); }} placeholder="Neighborhood, city, or campus" /><span className="location-hint">Type a place or use your device location.</span></label><button type="button" className="location-button" onClick={useMyLocation} disabled={locationBusy}><span>◎</span>{locationBusy ? 'Finding you…' : locationFound ? 'Location found ✓' : 'Use my location'}</button></div></section>
        <section className="form-section"><div className="form-section-heading"><span>02</span><div><h3>What are you in the mood for?</h3><p>A few interests help us make the stops feel like yours.</p></div></div><label className="field-label">YOUR KIND OF DAY<input value={interests} onChange={e => setInterests(e.target.value)} placeholder="Coffee, galleries, a quiet walk…" /></label><div className="interest-chips" aria-label="Interest ideas">{['Good coffee', 'Art & culture', 'Fresh air'].map((label, index) => <button type="button" key={label} onClick={() => setInterests(current => current ? `${current}, ${label}` : label)}><span>{['◒', '⌑', '✳'][index]}</span>{label}<b>+</b></button>)}</div></section>
        <section className="form-section"><div className="form-section-heading"><span>03</span><div><h3>Make it work for you</h3><p>Shape the pace, budget, and little practical details.</p></div></div><div className="form-grid"><label className="field-label">TIME YOU HAVE<select value={time} onChange={e => setTime(Number(e.target.value))}><option value="60">About 1 hour</option><option value="180">A few hours</option><option value="360">Half a day</option><option value="480">Most of the day</option></select></label><label className="field-label">SPENDING COMFORT <span className="optional">OPTIONAL</span><div className="input-prefix"><span>₹</span><input type="number" min="0" value={budget} onChange={e => setBudget(e.target.value)} placeholder="e.g. 2,000" /></div></label><label className="field-label">GETTING AROUND<select value={travelMode} onChange={e => setTravelMode(e.target.value as Criteria['travel_mode'])}><option value="WALK">Walking</option><option value="DRIVE">Driving</option><option value="TRANSIT">Public transit</option><option value="BICYCLE">Cycling</option></select></label><label className="field-label">PREFERRED SETTING<select value={setting} onChange={e => setSetting(e.target.value as Criteria['setting'])}><option value="any">A little of both</option><option value="indoor">Indoors</option><option value="outdoor">Outdoors</option></select></label><label className="field-label">WHO’S COMING?<input type="number" min="1" max="50" value={groupSize} onChange={e => setGroupSize(Number(e.target.value))} /></label><label className="field-label">DAY’S PACE<select value={pace} onChange={e => setPace(e.target.value as PlanRequest['pace'])}><option value="relaxed">Slow & easy</option><option value="balanced">A comfortable mix</option><option value="active">Full of energy</option></select></label><label className="field-label accessibility-field">ACCESSIBILITY NOTES <span className="optional">OPTIONAL</span><input value={accessibility} onChange={e => setAccessibility(e.target.value)} placeholder="Step-free, low walking…" /></label></div></section>
        <p className="privacy-note">Your starting area and preferences are sent to Google Maps and OpenRouter to find and plan places. Avoid entering sensitive personal details.</p>
        <button className="primary-button" disabled={busy}>{busy ? <><span className="spinner" /> Building your day…</> : <>Build my day <span>↗</span></>}</button>
      </form>
    </section>
    {error && <p className="error-banner" role="alert">{error}</p>}
    {recent.length > 0 && <section className="recent-section"><div className="section-heading"><div><div className="eyebrow">PICK UP WHERE YOU LEFT OFF</div><h2>Recent plans</h2></div><button className="quiet" onClick={reset}>Clear history</button></div>{recent.map((turn, index) => <button className="recent-card" key={`${turn.created_at}-${index}`} onClick={() => restore(turn.criteria)}><span className="recent-pin">◦</span><span>{turn.text}</span><span className="reuse">Reuse →</span></button>)}</section>}
    <footer className="home-footer">DAYMARK <span>Find your kind of day.</span></footer>
  </main>;
}

