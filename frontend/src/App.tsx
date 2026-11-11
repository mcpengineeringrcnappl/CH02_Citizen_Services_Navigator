import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { BookOpen, Building2, CheckCircle2, ClipboardList, Database, FileCode2, History as HistoryIcon, Layers, ShieldCheck } from 'lucide-react'
import { api, ApiError, errorDetail, post } from './api'
import type { Approval, Capability, Case, ConsultationRecord, Failure, History, Service, User, Workspace } from './api'
import ApiExplorer from './ApiExplorer'
import { KnowledgeBase, Quiz } from './KnowledgeBase'
import { topics } from './knowledge'
import './learning.css'

export function BoundaryDiagram() {
  return <div className="boundary-diagram" aria-label="React UI to LangGraph host to scoped MCP client to separate permits or welfare agency to PostgreSQL">
    {['React UI', 'LangGraph host', 'Scoped MCP client', 'Permits | Welfare', 'PostgreSQL'].map((label, index) => <div className="boundary-node" key={label}><span>{String(index + 1).padStart(2, '0')}</span><strong>{label}</strong><small>{['Demo cookie', 'Read-only graph', 'Official protocol', 'Independent boundaries', 'Atomic draft + audit'][index]}</small></div>)}
  </div>
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [identities, setIdentities] = useState<User[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspace, setWorkspace] = useState('north')
  const [services, setServices] = useState<Service[]>([])
  const [cases, setCases] = useState<Case[]>([])
  const [capabilities, setCapabilities] = useState<Capability[]>([])
  const [history, setHistory] = useState<History | null>(null)
  const [serviceId, setServiceId] = useState('parking-permit')
  const [caseRef, setCaseRef] = useState('')
  const [profile, setProfile] = useState({ resident: true, annual_income: 24000, household_size: 2, has_vehicle: true })
  const [question, setQuestion] = useState('')
  const [record, setRecord] = useState<ConsultationRecord | null>(null)
  const [appointment, setAppointment] = useState('')
  const [approval, setApproval] = useState<Approval | null>(null)
  const [failure, setFailure] = useState<Failure | null>(null)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [booting, setBooting] = useState(true)
  const [feedback, setFeedback] = useState('helpful')
  const [reason, setReason] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)
  const navigate = useNavigate()

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    async function restore() {
      try {
        const people = await api<{ identities: User[] }>('/demo-identities', { signal: controller.signal })
        if (active) setIdentities(people.identities)
        const person = await api<User>('/session', { signal: controller.signal })
        const councils = await api<{ workspaces: Workspace[] }>('/workspaces', { signal: controller.signal })
        const w = person.workspaces[0]
        const query = `?workspace_id=${w}`
        const [catalogue, authorizedCases, registry, past] = await Promise.all([
          api<{ services: Service[] }>(`/services${query}`, { signal: controller.signal }),
          api<{ cases: Case[] }>(`/cases${query}`, { signal: controller.signal }),
          api<{ capabilities: Capability[] }>(`${person.role === 'admin' ? '/admin' : ''}/capabilities${query}`, { signal: controller.signal }),
          api<History>(`/history${query}`, { signal: controller.signal }),
        ])
        if (active) {
          setUser(person); setWorkspaces(councils.workspaces); setWorkspace(w)
          setServices(catalogue.services); setCases(authorizedCases.cases); setCapabilities(registry.capabilities); setHistory(past)
        }
      } catch (error) {
        if (active && !(error instanceof ApiError && error.status === 401)) setFailure(errorDetail(error))
      } finally { if (active) setBooting(false) }
    }
    void restore()
    return () => { active = false; controller.abort() }
  }, [])

  async function perform(action: () => Promise<void>) {
    setBusy(true); setFailure(null); setNotice('')
    try { await action() } catch (error) { setFailure(errorDetail(error)) } finally { setBusy(false) }
  }
  async function loadContext(person: User, w: string) {
    setWorkspace(w); setRecord(null); setApproval(null); setCaseRef(''); setAppointment('')
    setQuestion(''); setReason(''); setFeedback('helpful')
    setProfile({ resident: true, annual_income: 24000, household_size: 2, has_vehicle: true })
    setServices([]); setCases([]); setCapabilities([]); setHistory(null)
    const query = `?workspace_id=${w}`
    const [catalogue, authorizedCases, registry, past] = await Promise.all([
      api<{ services: Service[] }>(`/services${query}`), api<{ cases: Case[] }>(`/cases${query}`),
      api<{ capabilities: Capability[] }>(`${person.role === 'admin' ? '/admin' : ''}/capabilities${query}`), api<History>(`/history${query}`),
    ])
    setServices(catalogue.services); setCases(authorizedCases.cases); setCapabilities(registry.capabilities); setHistory(past)
  }
  async function selectIdentity(identity: string) {
    const person = await post<User>('/session', { identity })
    setUser(person)
    const councils = await api<{ workspaces: Workspace[] }>('/workspaces')
    setWorkspaces(councils.workspaces)
    await loadContext(person, person.workspaces[0])
  }
  async function refreshHistory() { setHistory(await api<History>(`/history?workspace_id=${workspace}`)) }
  const selected = services.find(item => item.id === serviceId)
  const result = record?.result
  async function consult() {
    const value = await post<ConsultationRecord>('/requests', { workspace_id: workspace, service_id: serviceId, case_ref: caseRef || null, profile, question },
      { 'Idempotency-Key': crypto.randomUUID() })
    setRecord(value); setAppointment(''); setApproval(null)
    if (value.error) setFailure(value.error)
    await refreshHistory()
  }
  async function preview() {
    if (!record) return
    const value = await post<Approval>(`/requests/${record.id}/preview`, { workspace_id: workspace, appointment_id: appointment || null })
    setApproval(value); dialog.current?.showModal()
  }
  async function decide(decision: 'approve' | 'reject') {
    if (!approval) return
    const value = await post<{ status: string; draft_id: string | null }>(`/approvals/${approval.id}/decision`, { decision })
    setNotice(decision === 'approve' ? `Local draft saved: ${value.draft_id}. No application submitted or appointment booked.` : 'Preview rejected. Nothing was submitted or booked.')
    dialog.current?.close(); setApproval(null); await refreshHistory()
  }

  const planner = <section>
    <div className="learning-hero"><span className="eyebrow">CHAPTER 02 / PUBLIC-SECTOR SANDBOX</span><h1>One citizen journey.<br /><em>Clear agency boundaries.</em></h1><p>Explore illustrative guidance, authorized case context and sample appointments. Two agencies, one carefully scoped host.</p></div>
    <BoundaryDiagram />
    <div className="service-grid">{services.map(item => <button className={`service-card ${item.id === serviceId ? 'selected' : ''}`} key={item.id} onClick={() => { setServiceId(item.id); setCaseRef('') }} disabled={busy} aria-pressed={item.id === serviceId}><Building2 size={23} /><span className="eyebrow">{item.agency}</span><strong>{item.title}</strong><small>{item.description}</small></button>)}</div>
    <form className="panel request-form" onSubmit={event => { event.preventDefault(); void perform(consult) }}>
      <div className="section-title"><div><span className="eyebrow">SYNTHETIC DECLARATIONS ONLY</span><h2>Build your guidance request</h2></div><span className="pill">{selected?.agency ?? 'Select a service'} boundary</span></div>
      <div className="form-grid">
        <label>Annual household income (sample units)<input type="number" min="0" max="200000" required value={profile.annual_income} onChange={event => setProfile({ ...profile, annual_income: event.target.valueAsNumber })} /></label>
        <label>Household size<input type="number" min="1" max="8" required value={profile.household_size} onChange={event => setProfile({ ...profile, household_size: event.target.valueAsNumber })} /></label>
        <label>Authorized case reference<select value={caseRef} onChange={event => setCaseRef(event.target.value)}><option value="">No linked case</option>{cases.filter(item => item.agency === selected?.agency).map(item => <option key={item.ref} value={item.ref}>{item.ref} - {item.status}</option>)}</select></label>
        <div className="check-controls"><label><input type="checkbox" checked={profile.resident} onChange={event => setProfile({ ...profile, resident: event.target.checked })} />Local resident (synthetic)</label><label><input type="checkbox" checked={profile.has_vehicle} onChange={event => setProfile({ ...profile, has_vehicle: event.target.checked })} />Vehicle declaration</label></div>
      </div>
      <label>Optional question (retained as notes, not interpreted by an LLM)<textarea maxLength={500} rows={2} value={question} onChange={event => setQuestion(event.target.value)} placeholder="Do not enter real personal or regulated information." /></label>
      <button className="primary-button" disabled={busy || !selected || !user}>{busy ? 'Running bounded workflow...' : 'Generate guidance'} <ShieldCheck size={17} /></button>
    </form>
    {record && <div className="request-evidence"><strong>Request {record.id}</strong><span>{record.status} / correlation {record.correlation_id}</span></div>}
    {result && <section className="guidance-results" aria-label="Generated guidance">
      <div className="panel result-header"><span className="eyebrow">{result.service.agency} / GUIDANCE, NOT A GOVERNMENT DECISION</span><h2>{result.service.title}</h2><p>{result.summary}</p><div className={`screening ${result.eligibility.eligible ? 'positive' : 'review'}`}><CheckCircle2 size={21} /><strong>{result.eligibility.eligible ? 'Illustrative screening met' : 'Illustrative screening not met'}</strong></div><ul>{result.eligibility.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul><p className="muted">{result.eligibility.disclaimer}</p></div>
      <div className="two-column"><article className="panel"><h3>Document checklist</h3><ul>{result.service.documents.map(document => <li key={document}>{document}</li>)}</ul><p>Sample fee: {result.service.fee} units / {result.service.processing_days} illustrative processing days</p></article><article className="panel"><h3>Authorized case context</h3>{result.application ? <><strong>{result.application.status}</strong><p>{result.application.ref}</p><p>{result.application.next_action}</p></> : <p>No linked case selected. No unknown or foreign record was substituted.</p>}</article></div>
      <article className="panel"><h3>Sample appointment choices</h3><p>Optional note for your local draft. These are not real reservable slots.</p><div className="appointment-grid"><label className="appointment-card"><input type="radio" name="appointment" checked={!appointment} onChange={() => setAppointment('')} />No appointment note</label>{result.appointments.map(slot => <label className="appointment-card" key={slot.id}><input type="radio" name="appointment" checked={appointment === slot.id} onChange={() => setAppointment(slot.id)} /><strong>{new Date(slot.starts_at).toLocaleString()}</strong><small>{slot.location}</small></label>)}</div><button className="primary-button" disabled={busy} onClick={() => void perform(preview)}>Preview local guidance draft <ClipboardList size={17} /></button></article>
      <article className="panel"><h3>{result.referral.office}</h3><p>{result.referral.channel}</p><ol>{result.referral.next_steps.map(step => <li key={step}>{step}</li>)}</ol></article>
      <article className="panel"><h3>Six LangGraph stages / five real MCP tool calls</h3><div className="workflow-track">{result.workflow_steps.map((step, index) => <div key={step}><span>{index + 1}</span><strong>{step.replaceAll('_', ' ')}</strong></div>)}</div><details><summary>Invocation evidence and protocol</summary><pre>{JSON.stringify(record?.invocations, null, 2)}</pre></details></article>
      <article className="panel"><h3>Source provenance</h3>{result.sources.map(source => <div className="source-row" key={source.uri}><strong>{source.label}</strong><code>{source.uri}</code><small>{source.provider} / synthetic / {source.updated_at}</small></div>)}<p className="muted">{result.limitations}</p></article>
      <form className="panel feedback-form" onSubmit={event => { event.preventDefault(); void perform(async () => { await post(`/requests/${record?.id}/feedback`, { workspace_id: workspace, rating: feedback, reason }); setNotice('Feedback recorded in PostgreSQL.') }) }}><h3>Review this guidance</h3><label>Rating<select value={feedback} onChange={event => setFeedback(event.target.value)}><option value="helpful">Helpful</option><option value="incorrect">Flag incorrect guidance</option><option value="unsafe">Flag unsafe guidance</option></select></label><label>Reason<textarea value={reason} onChange={event => setReason(event.target.value)} maxLength={500} required={feedback !== 'helpful'} /></label><button className="outline-button" disabled={busy}>Send feedback</button></form>
    </section>}
  </section>
  const registry = <section><div className="learning-hero"><span className="eyebrow">ACTUAL SDK DISCOVERY</span><h1>Capabilities,<br /><em>owned by agencies.</em></h1><p>Independent tools, request resources and versioned prompts. Compound IDs preserve agency boundaries even when local tool names match.</p></div><BoundaryDiagram /><div className="registry-grid">{capabilities.map(capability => <article className="panel capability-card" key={capability.id}><span className="pill">{capability.provider} / {capability.kind}</span><h3>{capability.name.replaceAll('_', ' ')}</h3><p>{capability.description}</p><small>{capability.owner} / {capability.side_effect ? 'Approval-gated write' : 'Read-only'} / protocol {capability.protocol_version}</small><details><summary>Input contract and identifier</summary><pre>{JSON.stringify({ id: capability.id, uri: capability.uri, input_schema: capability.input_schema }, null, 2)}</pre></details></article>)}</div>{record && <button className="outline-button" disabled={busy} onClick={() => void perform(async () => { const value = await api(`/resources/${record.result?.service.agency ?? selected?.agency}?request_id=${record.id}&workspace_id=${workspace}`); setNotice(JSON.stringify(value)) })}>Read current request MCP resource</button>}</section>
  const historyView = <section><div className="learning-hero"><span className="eyebrow">POSTGRESQL / ACTOR-SCOPED</span><h1>Your journey,<br /><em>with an audit trail.</em></h1><p>Requests, local drafts and atomic approval evidence. History does not grant access to another citizen's requests.</p></div><button className="outline-button" disabled={busy} onClick={() => void perform(refreshHistory)}>Refresh history</button><div className="two-column"><article className="panel"><h2>Requests</h2>{history?.requests.map(item => <div className="history-row" key={item.id}><div><strong>{item.status}</strong><code>{item.id}</code><small>{new Date(item.created_at).toLocaleString()}</small></div><button disabled={busy} onClick={() => void perform(async () => { setRecord(await api<ConsultationRecord>(`/requests/${item.id}?workspace_id=${workspace}`)); setAppointment(''); navigate('/') })}>Inspect</button></div>)}{!history?.requests.length && <p>No requests saved in this scope.</p>}</article><article className="panel"><h2>Local drafts</h2>{history?.drafts.map(item => <div className="history-row" key={item.id}><strong>{item.id}</strong><small>{new Date(item.created_at).toLocaleString()}</small></div>)}{!history?.drafts.length && <p>No local drafts saved.</p>}</article></div><article className="panel"><h2>Audit evidence</h2>{history?.audit.map((entry, index) => <div className="source-row" key={`${entry.resource}:${index}`}><strong>{entry.action} / {entry.outcome}</strong><code>{entry.resource}</code><small>{entry.correlation_id}</small></div>)}</article></section>
  const administration = user?.role === 'admin' ? <section><div className="learning-hero"><span className="eyebrow">MUNICIPALITY POLICY</span><h1>Govern the boundary.<br /><em>Never bypass it.</em></h1><p>Disable capabilities per council. An administrator still cannot make one agency read another agency's records.</p></div><div className="registry-grid">{capabilities.map(item => <article className="panel" key={item.id}><h3>{item.id}</h3><p>{item.description}</p><button disabled={busy} onClick={() => void perform(async () => { await api(`/admin/capabilities/${item.id}`, { method: 'PATCH', body: JSON.stringify({ workspace_id: workspace, enabled: !item.enabled }) }); if (user) await loadContext(user, workspace); setNotice('Capability policy updated and audited.') })}>{item.enabled ? 'Disable' : 'Enable'} capability</button></article>)}</div><button className="outline-button" disabled={busy} onClick={() => void perform(async () => setNotice(JSON.stringify(await api('/telemetry'))))}>Read OpenTelemetry metrics</button></section> : <div className="panel"><h1>Administrator access required</h1><p>Select Maya Wells to inspect municipality policy.</p></div>

  return <div className="app-shell">
    <aside className="sidebar"><Link className="brand" to="/"><Building2 size={30} /><span>Civic<strong>Compass</strong><small>MCP ENGINEERING / 02</small></span></Link><span className="sidebar-caption">EXPLORE THE PROJECT</span>
      <nav aria-label="Main navigation"><Link to="/"><ShieldCheck size={18} />Citizen navigator</Link><Link to="/capabilities"><Layers size={18} />MCP capabilities</Link><Link to="/history"><HistoryIcon size={18} />Request history</Link><Link to="/api"><FileCode2 size={18} />API Explorer</Link><Link to="/knowledge/about"><BookOpen size={18} />Knowledge Base</Link><div className="knowledge-subnav">{topics.map(topic => <Link key={topic.id} to={`/knowledge/${topic.id}`}>{topic.title}</Link>)}</div>{user?.role === 'admin' && <Link to="/admin"><ShieldCheck size={18} />Agency administration</Link>}</nav>
      <div className="sidebar-bottom"><div className="sidebar-note"><Database size={17} /><p>PostgreSQL + official MCP<br />LangChain + LangGraph</p></div><Link className="quiz-link" to="/quiz"><CheckCircle2 size={18} />Check My Understanding</Link></div>
    </aside>
    <main><header className="topbar"><span className="pill">LITE / SYNTHETIC DATA ONLY</span><div className="context-controls"><label>Demo identity<select aria-label="Demo identity" disabled={busy || booting} value={user?.id ?? ''} onChange={event => void perform(() => selectIdentity(event.target.value))}><option value="" disabled>Select an identity</option>{identities.map(person => <option key={person.id} value={person.id}>{person.name} ({person.role})</option>)}</select></label>{user && <label>Municipality<select disabled={busy} value={workspace} onChange={event => { const w = event.target.value; void perform(() => loadContext(user, w)) }}>{workspaces.map(council => <option value={council.id} key={council.id}>{council.name}</option>)}</select></label>}</div></header>
      <div className="sandbox-banner"><ShieldCheck size={18} /><span>Fictional councils and illustrative rules. No real citizen records, official submissions, payments or appointment bookings.</span></div>
      <div className="main-content">{booting && <p role="status">Connecting to Civic Compass...</p>}{failure && <div className="error-panel" role="alert"><strong>{failure.category}</strong><p>{failure.message}</p>{failure.correlation_id && <small>Correlation: {failure.correlation_id}</small>}{user && <button disabled={busy} onClick={() => void perform(() => loadContext(user, workspace))}>Retry scoped data loading</button>}</div>}{notice && <div className="notice-panel" role="status">{notice}</div>}{!user && !booting && <div className="panel welcome"><h2>Select a synthetic identity above</h2><p>Alex: Havenbrook citizen. Riley: Riverton citizen. Jordan: Havenbrook caseworker. Maya: administrator of both fictional councils. This picker is not production authentication.</p><button className="primary-button" disabled={busy} onClick={() => void perform(() => selectIdentity('alex'))}>Explore as Alex Morgan</button></div>}
        <Routes><Route path="/" element={planner} /><Route path="/capabilities" element={registry} /><Route path="/history" element={historyView} /><Route path="/api" element={<ApiExplorer workspaceId={workspace} />} /><Route path="/knowledge/:topicId" element={<KnowledgeBase />} /><Route path="/knowledge" element={<Navigate to="/knowledge/about" replace />} /><Route path="/quiz" element={<Quiz />} /><Route path="/admin" element={administration} /><Route path="*" element={<div className="panel"><h1>Page not found</h1><Link to="/">Return to the citizen navigator</Link></div>} /></Routes>
      </div><footer>Chapter 02 / Citizen Services Navigator / Source evidence, independent approval, clear trust boundaries.</footer>
    </main>
    <dialog ref={dialog} className="approval-dialog" onCancel={() => setApproval(null)}><h2>Independent draft approval</h2>{failure && <div className="error-panel" role="alert">{failure.message}</div>}<p>{approval?.explanation}</p><p>Expires: {approval && new Date(approval.expires_at).toLocaleString()}</p><details><summary>Exact approval-bound snapshot</summary><pre>{JSON.stringify(approval?.snapshot, null, 2)}</pre></details><div className="dialog-actions"><button disabled={busy} onClick={() => void perform(() => decide('reject'))}>Reject preview</button><button className="primary-button" disabled={busy} onClick={() => void perform(() => decide('approve'))}>Confirm local draft</button></div><button disabled={busy} onClick={() => { dialog.current?.close(); setApproval(null) }}>Close without deciding</button></dialog>
  </div>
}
