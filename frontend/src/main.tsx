import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const api = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const stages = ["Assessment", "Validation", "Decision", "Execution"] as const;
type Project = {id: string; status: string; analysis: {vba: unknown; workbook: unknown}; source: unknown; generated: unknown; validation: unknown; execution?: unknown; audit?: unknown; approval?: unknown};
type Workspace = {items: Project[]; metrics: Record<string, number>};
const roiDefaults = {bots: 5, runs_per_month: 40, legacy_minutes: 30, new_minutes: 5,
  legacy_supervision_minutes: 12, new_supervision_minutes: 3, hourly_cost: 40,
  annual_infrastructure_cost: 1200, investment: 6000, annual_maintenance_cost: 1000};
const roiInputs: Record<keyof typeof roiDefaults, string> = {bots: "Bots", runs_per_month: "Monthly runs per bot",
  legacy_minutes: "Legacy processing minutes", new_minutes: "Modernized processing minutes",
  legacy_supervision_minutes: "Legacy supervision minutes", new_supervision_minutes: "Modernized supervision minutes",
  hourly_cost: "Hourly labor cost", annual_infrastructure_cost: "Annual infrastructure cost",
  investment: "One-time investment", annual_maintenance_cost: "Annual maintenance cost"};
const roiUnits: Record<string, string> = {annual_processing_hours_saved: " hours", annual_employee_hours_saved: " hours",
  annual_operational_benefit: "", annual_net_benefit: "", roi_percent: "%", payback_months: " months"};

const label = (key: string) => key.replaceAll("_", " ").replace(/^./, letter => letter.toUpperCase());
const number = (value: number) => new Intl.NumberFormat(undefined, {maximumFractionDigits: 2}).format(value);

function Evidence({value}: { value: unknown }) {
  if (value === null || value === undefined) return <p className="muted">No evidence yet.</p>;
  if (Array.isArray(value)) return value.length ? <ul className="evidence-list">{value.map((item, index) =>
    <li key={index}><Evidence value={item} /></li>)}</ul> : <p className="muted">None reported.</p>;
  if (typeof value === "object") return <dl className="evidence-fields">
    {Object.entries(value as Record<string, unknown>).map(([key, child]) => <div key={key}>
      <dt>{label(key)}</dt><dd><Evidence value={child} /></dd>
    </div>)}
  </dl>;
  return <span>{typeof value === "boolean" ? (value ? "Yes" : "No") : String(value)}</span>;
}

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("botmodernize.session") || "");
  const [workspace, setWorkspace] = useState<Workspace>();
  const [current, setCurrent] = useState<Project>();
  const [stage, setStage] = useState<(typeof stages)[number]>("Assessment");
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [dark, setDark] = useState(false);
  const [broken, setBroken] = useState(false);
  const [comment, setComment] = useState("");
  const [inputs, setInputs] = useState(roiDefaults);
  const [roi, setRoi] = useState<Record<string, number | null>>();

  async function call(path: string, options: {method?: string; body?: unknown; credential?: string} = {}) {
    const headers: Record<string, string> = {};
    const credential = options.credential ?? token;
    if (credential) headers.Authorization = `Bearer ${credential}`;
    if (options.body !== undefined) headers["Content-Type"] = "application/json";
    const response = await fetch(api + path, {method: options.method || "GET", headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body), signal: AbortSignal.timeout(90_000)});
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(typeof detail.detail === "string" ? detail.detail
        : Array.isArray(detail.detail) ? detail.detail.map((issue: {msg: string}) => issue.msg).join(". ")
        : `Request failed (HTTP ${response.status}).`);
    }
    return response;
  }

  async function run(title: string, action: () => Promise<void>) {
    setPending(title); setError(""); setSuccess("");
    try { await action(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unexpected failure"); }
    finally { setPending(""); }
  }

  async function refresh(credential?: string) {
    setWorkspace(await (await call("/demo/projects", {credential})).json() as Workspace);
  }

  async function start() {
    const session = await (await call("/demo/sessions", {method: "POST", credential: ""})).json();
    setToken(session.token);
    sessionStorage.setItem("botmodernize.session", session.token);
    setCurrent(undefined);
    await refresh(session.token);
    setSuccess("Demo session started.");
  }

  async function establish() {
    const project = await (await call("/demo/projects", {method: "POST"})).json() as Project;
    setCurrent(project);
    setStage("Assessment");
    await refresh();
  }

  async function transition(path: string, nextStage: (typeof stages)[number], body?: unknown) {
    if (!current) return;
    setCurrent(await (await call(`/demo/projects/${current.id}/${path}`, {method: "POST", body})).json() as Project);
    setStage(nextStage);
    await refresh();
  }

  async function download(route: string, filename: string) {
    if (!current) return;
    const response = await call(`/demo/projects/${current.id}/${route}`);
    const name = response.headers.get("Content-Disposition")?.match(/filename="?([^";]+)"?/i)?.[1] || filename;
    const url = URL.createObjectURL(await response.blob());
    const element = document.createElement("a");
    element.href = url;
    element.download = name;
    document.body.append(element);
    element.click();
    element.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1500);
    setSuccess(`Received ${name}.`);
  }

  const disabled = Boolean(pending);
  const ready = Boolean(token);
  const accepted = current?.status === "approved" || current?.status === "executed";

  return <div className={dark ? "app dark" : "app"}>
    <a className="skip" href="#main">Skip to main content</a>
    <header className="bar"><div><span className="brandmark" aria-hidden="true">↗</span><strong>BotModernize AI</strong></div>
      <nav aria-label="Primary"><a href="#migration">Migration</a><a href="#history">Project history</a><a href="#roi">ROI model</a></nav>
      <div className="bar-actions">
        <button type="button" className="quiet" aria-pressed={dark} onClick={() => setDark(!dark)}>{dark ? "Light theme" : "Dark theme"}</button>
        <button type="button" disabled={disabled} className="quiet" onClick={() => void run("Starting demo session", start)}>{ready ? "Start new session" : "Try Live Demo"}</button>
      </div>
    </header>
    <main id="main">
      <div className="intro"><h1>Migration workbench</h1><p>Inspect the synthetic VBA and workbook fixture, validate the translated workflow, then review it before execution.</p></div>
      <div aria-live="polite">{pending && <p role="status" className="notice">{pending}… A free backend may take a moment to start.</p>}{success && <p className="notice">{success}</p>}</div>
      {error && <p role="alert" className="notice error">{error}</p>}
      {workspace && <dl className="metrics">{Object.entries(workspace.metrics).map(([key, value]) =>
        <div key={key}><dt>{label(key)}</dt><dd>{number(value)}</dd></div>)}</dl>}
      <section id="migration" className="panel">
        <div className="section-head"><div><h2>Synthetic workbook migration</h2>
          {current && <p className="muted">Project <code>{current.id}</code> · {label(current.status)}</p>}</div>
          <button disabled={!ready || disabled} onClick={() => void run("Assessing synthetic workbook", establish)}>Assess synthetic workbook</button></div>
        {!current && <p className="muted">{ready ? "Start an assessment or open a project from history." : "Start a demo session to assess the fixture."}</p>}
        {current && <>
          <ol className="stages" aria-label="Migration stages">{stages.map((item, i) => <li key={item}>
            <button type="button" className="quiet" aria-pressed={item === stage} onClick={() => setStage(item)}><small>0{i + 1}</small>{item}</button>
          </li>)}</ol>
          {stage === "Assessment" && <div className="analysis-grid">
            <article><h3>VBA analysis</h3><Evidence value={current.analysis.vba} /></article>
            <article><h3>Workbook analysis</h3><Evidence value={current.analysis.workbook} /></article>
            <article><h3>Original VBA</h3><pre>{String(current.source)}</pre></article>
            <article><h3>Translated Python</h3><pre>{String(current.generated)}</pre></article>
            <div className="actions">
              <button className="quiet" disabled={disabled} onClick={() => void run("Downloading source workbook", () => download("artifacts/source", "source.xlsx"))}>Download source</button>
              <button className="quiet" disabled={disabled} onClick={() => void run("Downloading generated code", () => download("artifacts/generated", "generated.py"))}>Download generated code</button>
              <button onClick={() => setStage("Validation")}>Review validation</button>
            </div>
          </div>}
          {stage === "Validation" && <article><h3>Validation evidence</h3><Evidence value={current.validation} />
            {!accepted && <div className="actions"><label className="inline"><input type="checkbox" checked={broken} onChange={e => setBroken(e.target.checked)} /> Inject a validation fault</label>
              <button disabled={disabled} onClick={() => void run("Comparing legacy and translated output", () => transition("validate", "Validation", {broken}))}>Run validation</button></div>}
            {current.status === "validated" && <button className="quiet" onClick={() => setStage("Decision")}>Review approval</button>}
          </article>}
          {stage === "Decision" && <article><h3>Reviewer decision</h3>
            {current.approval != null && <Evidence value={current.approval} />}
            {current.status === "validated" ? <><label>Reviewer comment<textarea maxLength={300} value={comment} onChange={e => setComment(e.target.value)} /></label>
              <div className="actions"><button disabled={disabled} onClick={() => void run("Approving migration", () => transition("decision", "Execution", {decision: "approve", comment}))}>Approve migration</button>
              <button className="quiet" disabled={disabled} onClick={() => void run("Rejecting migration", () => transition("decision", "Decision", {decision: "reject", comment}))}>Reject migration</button></div></>
              : <p className="muted">{accepted ? "This project is approved." : current.status === "rejected" ? "This project was rejected." : "Passing validation is required before approval."}</p>}
          </article>}
          {current.audit != null && <details className="audit"><summary>Project audit trail</summary><Evidence value={current.audit} /></details>}
          {stage === "Execution" && <article><h3>Execution evidence</h3><Evidence value={current.execution} />
            {accepted ? <div className="actions">
              {current.status === "approved" && <button disabled={disabled} onClick={() => void run("Executing approved migration", () => transition("execute", "Execution"))}>Execute migration</button>}
              <button className="quiet" disabled={disabled} onClick={() => void run("Downloading migration package", () => download("package", "migration.zip"))}>Download approved package</button>
            </div> : <p className="muted">Approval is required for execution and package download.</p>}
          </article>}
        </>}
      </section>
      <section id="history" className="panel"><div className="section-head"><h2>Project history</h2>
        <button className="quiet" disabled={!ready || disabled} onClick={() => void run("Loading project history", () => refresh())}>Refresh history</button></div>
        {!workspace?.items.length ? <p className="muted">No projects loaded.</p> :
          <ul className="history">{workspace.items.map(project => <li key={project.id}><button className="quiet" disabled={disabled} onClick={() => void run("Loading project evidence", async () => {
            setCurrent(await (await call(`/demo/projects/${project.id}`)).json() as Project); setStage("Assessment"); setComment("");
          })}>Open {project.id.slice(0, 8)}</button> <span>{label(project.status)}</span></li>)}</ul>}
      </section>
      <section id="roi" className="panel"><h2>Migration ROI model</h2>
        <p className="muted">Estimate annual labor savings and payback from your assumptions. Enter financial inputs in one consistent currency.</p>
        <form onSubmit={e => {e.preventDefault(); void run("Calculating ROI", async () => {
          setRoi(await (await call("/demo/roi", {method: "POST", body: inputs})).json());
        });}}>
          <div className="roi-grid">{(Object.keys(roiDefaults) as Array<keyof typeof roiDefaults>).map(key => <label key={key}>{roiInputs[key]}
            <input type="number" min={key === "bots" || key === "runs_per_month" ? 1 : 0}
              step={key === "bots" || key === "runs_per_month" ? 1 : "any"} required value={Number.isNaN(inputs[key]) ? "" : inputs[key]}
              onChange={e => setInputs(old => ({...old, [key]: e.target.valueAsNumber}))} /></label>)}</div>
          <button disabled={!ready || disabled}>Calculate ROI</button>
        </form>
        {roi && <dl className="metrics roi-results">{Object.entries(roi).map(([key, value]) =>
          <div key={key}><dt>{label(key)}</dt><dd>{value == null ? "Not reached" : `${number(value)}${roiUnits[key] ?? ""}`}</dd></div>)}</dl>}
      </section>
    </main>
  </div>;
}

createRoot(document.getElementById("root")!).render(<App />);
