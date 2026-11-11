import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BookOpen, CheckCircle2, Code2, ShieldCheck } from 'lucide-react'
import { questions, topics } from './knowledge'

export function KnowledgeBase() {
  const { topicId } = useParams()
  const topic = topics.find(item => item.id === topicId)
  if (!topic) return <div className="panel"><h1>Knowledge topic not found</h1><Link to="/knowledge/about">About this Project</Link></div>
  return <section className="knowledge-base">
    <div className="learning-hero"><span className="eyebrow">KNOWLEDGE BASE / CHAPTER 02</span><h1>{topic.title}</h1><p>{topic.subtitle}</p></div>
    <div className="api-ribbon"><div><strong>2</strong><span>bounded agencies</span></div><div><strong>16</strong><span>MCP capabilities</span></div><div><strong>6</strong><span>LangGraph stages</span></div><div><strong>49</strong><span>assessment questions</span></div></div>
    <div className="info-callout"><ShieldCheck size={24} /><p><strong>Authority is never inferred from text.</strong> Actor, municipality, agency, capability policy and independent approval are enforced separately. These fictional services never submit an application or reserve an appointment.</p></div>
    {topic.id === 'architecture' && <div className="trust-boundaries"><article className="panel"><span className="eyebrow">HOST BOUNDARY</span><h3>Python / LangGraph</h3><p>Trusted identity + selected municipality + fixed service agency.</p><div className="two-column"><div className="agency-boundary"><strong>Permits server</strong><p>Parking and home improvement only.</p></div><div className="agency-boundary"><strong>Welfare server</strong><p>Housing and school meals only.</p></div></div><p>Separate server scopes. Neither agency can inspect or execute the other's records or approvals.</p></article></div>}
    {topic.id === 'workflow' && <div className="workflow-track">{['Catalogue', 'Eligibility', 'Case status', 'Appointments', 'Referral', 'Composition'].map((stage, index) => <div key={stage}><span>{index + 1}</span><strong>{stage}</strong></div>)}</div>}
    <div className={topic.id === 'glossary' ? 'glossary-grid' : 'knowledge-cards'}>{topic.facts.map(([heading, answer, explanation], index) => <article className="panel" key={heading}><span className="eyebrow">{String(index + 1).padStart(2, '0')} / {topic.title}</span><h3>{heading}</h3><p><strong>{answer}</strong></p><p className="muted">{explanation}</p></article>)}</div>
    {topic.id === 'code' && <article className="panel"><Code2 size={25} /><h2>Follow the actual implementation</h2><pre>{`React typed request
  -> api.py: actor + workspace + input checks
  -> navigator_agent.py: six-node StateGraph
  -> mcp_adapter.py: scoped official SDK client
  -> permits_mcp.py OR welfare_mcp.py
  -> domain.py: agency-owned rules and case access

Separate write path:
  preview -> exact JSONB snapshot -> independent decision
  -> save_request_draft -> store.py transaction
  -> local draft + audit, once per approval`}</pre><p>LangChain tools invoke the real MCP adapter; source Documents carry provenance into validated composition. Raw internal prompts are not displayed. The free-text question is retained as notes, not interpreted by a model.</p></article>}
    {topic.id === 'tools' && <article className="panel"><h2>Runtime and verification tools</h2><p>Python 3.13, FastAPI, Pydantic, official MCP SDK 2.3.0, LangChain 1.x, LangGraph 1.x, Psycopg 3, PostgreSQL 17, OpenTelemetry SDK; React 19, TypeScript, React Router, Vite, Lucide; Pytest/pytest-asyncio, Vitest/Testing Library and Playwright. Docker Compose runs the three isolated services. Locked dependencies are shipped with the project.</p><p>Lite gates: verified citizen authentication, durable graph checkpoints, encrypted regulated-data handling, external telemetry collection, authorization reviews, database migrations/backups and production SLOs.</p></article>}
    {topic.id === 'api' && <div className="panel"><Link className="primary-button" to="/api">Explore the live HTTP contract</Link><a className="outline-button" href="/docs" target="_blank" rel="noreferrer">Open Swagger</a><p>MCP: six tools, one resource template and one governed prompt per agency; sixteen independently identified capabilities total.</p></div>}
    <Link className="outline-button" to="/quiz"><BookOpen size={17} />Check My Understanding - 7 questions on this topic</Link>
  </section>
}

export function Quiz() {
  const [topicId, setTopicId] = useState(topics[0].id)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [graded, setGraded] = useState(false)
  const topic = topics.find(item => item.id === topicId) ?? topics[0]
  const items = questions(topic)
  const score = items.filter(item => answers[item.id] === item.correct).length
  function chooseTopic(id: string) { setTopicId(id); setAnswers({}); setGraded(false) }
  return <section className="quiz-page"><div className="learning-hero"><span className="eyebrow">ASSESSMENT / 7 TOPICS / 49 CURATED QUESTIONS</span><h1>Check My Understanding</h1><p>Seven authored questions for each learning menu. Grade your answers, read the explanations and retry without submitting personal data.</p></div>
    <div className="quiz-topic-grid">{topics.map(item => <button className={item.id === topicId ? 'selected' : ''} key={item.id} aria-pressed={item.id === topicId} onClick={() => chooseTopic(item.id)}>{item.title}<small>7 questions</small></button>)}</div>
    <form onSubmit={event => { event.preventDefault(); setGraded(true) }}>
      <article className="panel"><h2>{topic.title}</h2><p>{topic.subtitle}</p>{graded && <div className="notice-panel" role="status"><CheckCircle2 size={19} /> Score: {score} / {items.length}. Read each explanation below before retrying.</div>}</article>
      {items.map((item, index) => <fieldset className="panel quiz-question" key={item.id}><legend>{index + 1}. {item.prompt}</legend>{item.choices.map(choice => <label className={`quiz-choice ${graded && choice === item.correct ? 'correct' : ''}`} key={choice}><input type="radio" name={item.id} required disabled={graded} checked={answers[item.id] === choice} onChange={() => setAnswers({ ...answers, [item.id]: choice })} />{choice}</label>)}{graded && <p className="answer-explanation"><strong>{answers[item.id] === item.correct ? 'Correct.' : 'Review:'} {item.correct}</strong> {item.explanation}</p>}</fieldset>)}
      <button className="primary-button" disabled={graded}>Grade my answers</button><button className="outline-button" type="button" onClick={() => { setAnswers({}); setGraded(false) }}>Reset this topic</button>
    </form>
  </section>
}
