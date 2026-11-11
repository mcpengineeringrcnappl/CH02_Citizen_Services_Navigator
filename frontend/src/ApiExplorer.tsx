import { useEffect, useState } from 'react'
import { ArrowUpRight, Braces, Play, Search } from 'lucide-react'
import { api, errorDetail, specification } from './api'

interface Schema { $ref?: string; type?: string; properties?: Record<string, Schema>; [key: string]: unknown }
interface Parameter { name: string; in: string; required?: boolean; description?: string; schema: Schema }
interface Operation {
  summary: string; description?: string; tags?: string[]; security?: object[];
  parameters?: Parameter[];
  requestBody?: { content: Record<string, { schema: Schema }> };
  responses: Record<string, { description: string; content?: Record<string, { schema: Schema }> }>;
}
export interface OpenApi {
  info: { title: string; version: string; description: string };
  paths: Record<string, Record<string, Operation>>;
  components: { schemas: Record<string, Schema> };
}
function operations(spec: OpenApi) {
  return Object.entries(spec.paths).flatMap(([path, methods]) =>
    Object.entries(methods).filter(([method]) => ['get', 'post', 'patch', 'delete', 'put'].includes(method))
      .map(([method, operation]) => ({ path, method, operation })))
}

export default function ApiExplorer({ workspaceId }: { workspaceId: string }) {
  const [spec, setSpec] = useState<OpenApi | null>(null)
  const [query, setQuery] = useState('')
  const [failure, setFailure] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [response, setResponse] = useState<{ path: string; body: unknown } | null>(null)
  const [running, setRunning] = useState('')
  useEffect(() => {
    let active = true
    specification<OpenApi>().then(value => { if (active) { setSpec(value); setFailure('') } })
      .catch(error => { if (active) setFailure(errorDetail(error).message) })
    return () => { active = false }
  }, [attempt])
  async function tryRead(path: string) {
    setRunning(path)
    try {
      const needsWorkspace = ['/services', '/cases', '/capabilities', '/history', '/admin/capabilities'].some(suffix => path === `/api/v1${suffix}`)
      const target = `${path.slice('/api/v1'.length)}${needsWorkspace ? `?workspace_id=${encodeURIComponent(workspaceId)}` : ''}`
      setResponse({ path, body: await api(target) })
    } catch (error) { setResponse({ path, body: { error: errorDetail(error) } }) }
    finally { setRunning('') }
  }
  function resolve(schema: Schema) {
    return schema.$ref && spec ? spec.components.schemas[schema.$ref.split('/').at(-1) ?? ''] ?? schema : schema
  }
  const all = spec ? operations(spec) : []
  const filtered = all.filter(item => `${item.path} ${item.method} ${item.operation.summary} ${item.operation.tags?.join(' ')}`.toLowerCase().includes(query.toLowerCase()))
  return <section className="api-explorer">
    <div className="learning-hero"><span className="eyebrow">ONE CONTRACT. TWO WAYS TO EXPLORE.</span><h1>Your API, <em>in the open.</em></h1><p>Live documentation from the backend OpenAPI schema. Every HTTP operation, parameter, body and response stays aligned with Swagger.</p>
      <a className="primary-button" href="/docs" target="_blank" rel="noreferrer">Open Swagger UI <ArrowUpRight size={16} /></a>
      <a className="outline-button" href="/openapi.json" target="_blank" rel="noreferrer">OpenAPI JSON <Braces size={16} /></a>
    </div>
    <div className="api-ribbon"><div><strong>{all.length || '—'}</strong><span>documented operations</span></div><div><strong>3.1</strong><span>OpenAPI contract</span></div><div><strong>Typed</strong><span>inputs + outputs</span></div><div><strong>Scoped</strong><span>cookie identity + workspace</span></div></div>
    <div className="info-callout"><Braces size={20} /><p><strong>REST is not MCP.</strong> These routes serve the React UI. The LangGraph host separately uses official SDK MCP connections to agency tools, resources and prompts. Read-only requests can be tried here; use Swagger for explicit writes. Writes require <code>X-Requested-With: civic</code>; guidance also requires <code>Idempotency-Key</code>.</p></div>
    {failure && <div role="alert" className="error-panel">{failure}<button onClick={() => setAttempt(n => n + 1)}>Retry schema loading</button></div>}
    {!spec && !failure && <p role="status">Loading the live OpenAPI contract…</p>}
    <label className="api-search"><Search size={17} /><input aria-label="Search API documentation" placeholder="Search method, path, operation or category…" value={query} onChange={event => setQuery(event.target.value)} /></label>
    <div className="api-operation-list">{filtered.map(({ path, method, operation }) => <details className="panel api-operation" key={`${method}:${path}`}>
      <summary><span className={`method method-${method}`}>{method.toUpperCase()}</span><code>{path}</code><strong>{operation.summary}</strong></summary>
      <div className="operation-content"><p>{operation.description ?? operation.summary}</p><p><strong>Access:</strong> {operation.security?.length ? 'Demo session cookie required; role/workspace checks enforced server-side.' : 'Public local-demo endpoint.'}</p>
        <h3>Parameters & headers</h3>
        {operation.parameters?.map(parameter => <div className="parameter-row" key={`${parameter.in}:${parameter.name}`}><code>{parameter.name}</code><span>{parameter.in} · {parameter.required ? 'required' : 'optional'}</span><p>{parameter.description ?? JSON.stringify(parameter.schema)}</p></div>)}
        {operation.requestBody && <><h3>Request body · application/json</h3><pre>{JSON.stringify(resolve(operation.requestBody.content['application/json'].schema), null, 2)}</pre></>}
        <h3>Response contracts</h3>{Object.entries(operation.responses).map(([status, value]) => <details key={status}><summary><code>{status}</code> · {value.description}</summary><pre>{JSON.stringify(resolve(value.content?.['application/json']?.schema ?? {}), null, 2)}</pre></details>)}
        {method === 'get' && !path.includes('{') && <button className="outline-button" disabled={!!running} onClick={() => void tryRead(path)}><Play size={14} />{running === path ? 'Requesting…' : 'Try GET with current session'}</button>}
        {response?.path === path && <div className="live-api-response" role="status"><h3>Actual response</h3><pre>{JSON.stringify(response.body, null, 2)}</pre></div>}
      </div>
    </details>)}</div>
    {spec && !filtered.length && <p>No API operations match this filter.</p>}
    {spec && <details className="panel all-schemas"><summary>All shared schemas ({Object.keys(spec.components.schemas).length})</summary><pre>{JSON.stringify(spec.components.schemas, null, 2)}</pre></details>}
  </section>
}
