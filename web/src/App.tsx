import { lazy, Suspense, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bot,
  Check,
  ChevronDown,
  Clock3,
  Database,
  Factory,
  Gauge,
  Layers3,
  LogOut,
  Menu,
  RefreshCw,
  ShieldCheck,
  Wrench,
  X,
} from "lucide-react";
import { api } from "./api";
import {
  Badge,
  Empty,
  ErrorBox,
  label,
  Metric,
  number,
  pct,
  Progress,
} from "./components";
import type {
  AssistantAnswer,
  Die,
  DieHistory,
  DQ,
  Line,
  Loss,
  OeeResult,
  Order,
  Shift,
  Summary,
} from "./types";

const TrendChart = lazy(() =>
  import("./charts").then((m) => ({ default: m.TrendChart })),
);
const ParetoChart = lazy(() =>
  import("./charts").then((m) => ({ default: m.ParetoChart })),
);
const WearChart = lazy(() =>
  import("./charts").then((m) => ({ default: m.WearChart })),
);
function ChartFrame({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={<div className="chart" aria-label="Loading chart" />}>
      {children}
    </Suspense>
  );
}

type Page = "overview" | "lines" | "dies" | "orders" | "quality";
const pages = [
  { id: "overview", title: "Plant overview", icon: Gauge },
  { id: "lines", title: "Line performance", icon: Activity },
  { id: "dies", title: "Dies & tooling", icon: Layers3 },
  { id: "orders", title: "Work orders", icon: Wrench },
  { id: "quality", title: "Data quality", icon: Database },
] as const;

function Login({ onLogin }: { onLogin: (role: string) => void }) {
  const [role, setRole] = useState("viewer");
  const [password, setPassword] = useState("pressline-demo");
  const mutation = useMutation({
    mutationFn: () =>
      api<{ access_token: string }>("/auth/token", {
        username: role,
        password,
      }),
    onSuccess: (data) => {
      sessionStorage.setItem("token", data.access_token);
      sessionStorage.setItem("role", role);
      onLogin(role);
    },
  });
  return (
    <main className="login">
      <div className="login-intro">
        <Factory size={40} />
        <div className="eyebrow">PRESSLINE MONITOR</div>
        <h1>
          A clearer view of
          <br />
          your shop floor.
        </h1>
        <p>
          Production performance, tooling health and maintenance. Connected by
          data.
        </p>
        <div className="login-footer">
          OPEN SOURCE · SIMULATED PLANT · SEED 42
        </div>
      </div>
      <form
        className="login-form"
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate();
        }}
      >
        <span className="eyebrow">WELCOME TO THE DEMO</span>
        <h2>Enter the control room</h2>
        <p className="muted">Explore a reproducible metal-stamping plant.</p>
        <label htmlFor="role">Demo role</label>
        <select
          id="role"
          value={role}
          onChange={(e) => setRole(e.target.value)}
        >
          <option value="viewer">Viewer — explore plant data</option>
          <option value="maintenance">Maintenance — manage work orders</option>
          <option value="admin">Admin — full demo access</option>
        </select>
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <p className="small muted">Demo password: pressline-demo</p>
        <ErrorBox error={mutation.error} />
        <button className="primary" disabled={mutation.isPending}>
          {mutation.isPending ? "Connecting…" : "Open dashboard"}
        </button>
        <p className="small muted">
          All parts, lines and production data are fictional.
        </p>
      </form>
    </main>
  );
}

export default function App() {
  const [role, setRole] = useState(
    sessionStorage.getItem("token")
      ? sessionStorage.getItem("role") || "viewer"
      : "",
  );
  const [page, setPage] = useState<Page>("overview");
  const [selectedLine, setSelectedLine] = useState("L1");
  const [mobile, setMobile] = useState(false);
  const [assistant, setAssistant] = useState(false);
  const client = useQueryClient();
  const logout = () => {
    sessionStorage.clear();
    setRole("");
    client.clear();
  };
  useEffect(() => {
    const expire = () => {
      sessionStorage.clear();
      setRole("");
      client.clear();
    };
    window.addEventListener("session-expired", expire);
    return () => window.removeEventListener("session-expired", expire);
  }, [client]);
  const lines = useQuery({
    queryKey: ["lines"],
    queryFn: () => api<Line[]>("/lines"),
    enabled: !!role,
  });
  if (!role) return <Login onLogin={setRole} />;
  return (
    <div className="shell">
      <a href="#content" className="skip">
        Skip to content
      </a>
      <aside className={mobile ? "sidebar mobile-open" : "sidebar"}>
        <a
          className="brand"
          href="#"
          onClick={() => setPage("overview")}
          aria-label="Pressline Monitor home"
        >
          <div className="brand-mark">
            <Factory size={23} />
          </div>
          <div>
            PRESSLINE<span>MONITOR</span>
          </div>
        </a>
        <div className="workspace">
          <span className="workspace-symbol">P</span>
          <div>
            Demo stamping plant<small>Manufacturing intelligence</small>
          </div>
          <ChevronDown size={14} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {pages.map((p) => (
            <button
              key={p.id}
              className={page === p.id ? "nav active" : "nav"}
              aria-current={page === p.id ? "page" : undefined}
              onClick={() => {
                setPage(p.id);
                setMobile(false);
              }}
            >
              <p.icon size={19} />
              {p.title}
              {p.id === "orders" && <span className="nav-count">WO</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="demo-note">
            <ShieldCheck size={18} />
            <div>
              Built for the shop floor
              <small>
                Powered by simulated data.
                <br />
                Every event. Fully traceable.
              </small>
            </div>
          </div>
          <button className="user" onClick={logout}>
            <span className="avatar">{role[0].toUpperCase()}</span>
            <span>
              {label(role)}
              <small>Demo account · Sign out</small>
            </span>
            <LogOut size={17} />
          </button>
        </div>
      </aside>
      <div className="main-wrap">
        <header className="topbar">
          <button
            className="icon-button mobile-toggle"
            aria-label="Toggle navigation"
            onClick={() => setMobile(!mobile)}
          >
            <Menu size={20} />
          </button>
          <div className="breadcrumb">
            Workspace <span>/</span>{" "}
            <strong>{pages.find((p) => p.id === page)?.title}</strong>
          </div>
          <div className="topbar-right">
            <span className="simulation">
              <span />
              Simulation environment
            </span>
            <button
              className="assistant-button"
              onClick={() => setAssistant(true)}
            >
              <Bot size={17} />
              Ask assistant
            </button>
          </div>
        </header>
        <main id="content" className="content">
          <ErrorBox error={lines.error} />
          {lines.isPending ? (
            <Empty>Connecting to plant data…</Empty>
          ) : (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">PRODUCTION INTELLIGENCE</div>
                  <h1>{pages.find((p) => p.id === page)?.title}</h1>
                  <p className="muted">
                    {
                      {
                        overview:
                          "Your shop floor at a glance. Every line, every shift.",
                        lines:
                          "Understand what drives your production performance.",
                        dies: "Stay ahead of wear. Plan maintenance with confidence.",
                        orders:
                          "Turn tooling insights into accountable action.",
                        quality:
                          "Trust starts with the data behind every metric.",
                      }[page]
                    }
                  </p>
                </div>
                <div className="page-actions">
                  <span className="date-chip">
                    <Clock3 size={15} />
                    {lines.data?.[0]?.day || "No data yet"}
                    <span className="small muted">Latest plant day</span>
                  </span>
                  <button
                    className="icon-button"
                    aria-label="Refresh data"
                    onClick={() => void client.invalidateQueries()}
                  >
                    <RefreshCw size={17} />
                  </button>
                </div>
              </div>
              <Suspense fallback={<Empty>Loading visualization…</Empty>}>
                {page === "overview" && (
                  <Overview
                    lines={lines.data || []}
                    onLine={(id) => {
                      setSelectedLine(id);
                      setPage("lines");
                    }}
                    onDies={() => setPage("dies")}
                  />
                )}{" "}
                {page === "lines" && (
                  <LineDetail lines={lines.data || []} initial={selectedLine} />
                )}{" "}
                {page === "dies" && <Dies />}{" "}
                {page === "orders" && <Orders role={role} />}{" "}
                {page === "quality" && <Quality />}
              </Suspense>
              <footer className="page-footer">
                <span>
                  PRESSLINE MONITOR <span className="footer-separator">/</span>{" "}
                  A reproducible manufacturing lab
                </span>
                <span>Europe/Belgrade · Latest processed data</span>
              </footer>
            </>
          )}
        </main>
      </div>
      {assistant && <Assistant onClose={() => setAssistant(false)} />}
    </div>
  );
}

function Overview({
  lines,
  onLine,
  onDies,
}: {
  lines: Line[];
  onLine: (line: string) => void;
  onDies: () => void;
}) {
  const dies = useQuery({
    queryKey: ["dies"],
    queryFn: () => api<Die[]>("/dies"),
  });
  const trend = useQuery({
    queryKey: ["oee", "L1"],
    queryFn: () => api<OeeResult>("/lines/L1/oee"),
  });
  const downtime = useQuery({
    queryKey: ["downtime"],
    queryFn: () => api<Loss[]>("/downtime/pareto"),
  });
  if (!lines.some((l) => l.day))
    return (
      <Empty>
        No processed production data. Run <code>pressline demo</code> to load
        the seeded plant.
      </Empty>
    );
  const planned = lines.reduce((s, l) => s + l.summary.planned_s, 0);
  const good = lines.reduce((s, l) => s + l.summary.good, 0);
  const scrap = lines.reduce((s, l) => s + l.summary.scrap, 0);
  const weightedOee = planned
    ? lines.reduce((s, l) => s + l.summary.oee * l.summary.planned_s, 0) /
      planned
    : 0;
  const alerts =
    dies.data?.filter((d) => d.wear_alert || d.remaining_pct <= 10) || [];
  return (
    <>
      <div className="overview-note">
        <span>
          <span className="status-dot" />
          Plant snapshot
        </span>
        <span>
          3 press lines <span className="dot-divider">·</span> 3 shifts{" "}
          <span className="dot-divider">·</span> 6 production dies
        </span>
        <span className="small">Deterministic demo / seed 42</span>
      </div>
      <section
        className="metrics-grid"
        aria-label="Plant key performance indicators"
      >
        <Metric
          title="PLANT OEE"
          value={pct(weightedOee)}
          note="Planned-time weighted across lines"
        >
          <span className="metric-tag">Target 85%</span>
        </Metric>
        <Metric
          title="GOOD PARTS"
          value={number(good)}
          note="Accepted parts · latest plant day"
        >
          <Check className="metric-icon" size={22} />
        </Metric>
        <Metric
          title="SCRAP RATE"
          value={pct(good + scrap ? scrap / (good + scrap) : 0)}
          note={`${number(scrap)} rejected parts`}
        >
          <span className="metric-tag neutral">Quality</span>
        </Metric>
        <Metric
          title="DIES TO REVIEW"
          value={String(alerts.length).padStart(2, "0")}
          note="Wear alert or ≤10% life remaining"
        >
          <Wrench className="metric-icon amber" size={22} />
        </Metric>
      </section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Production lines</h2>
            <p className="muted small">Latest processed day · OEE target 85%</p>
          </div>
          <button className="text-button" onClick={() => onLine("L1")}>
            Explore performance{" "}
          </button>
        </div>
        <div className="line-grid">
          {lines.map((line, i) => (
            <button
              className="line-card"
              key={line.id}
              onClick={() => onLine(line.id)}
            >
              <div className="line-card-top">
                <span className="line-id">{line.id}</span>
                <Badge value={line.state} />
              </div>
              <h3>{line.name}</h3>
              <p className="muted small">
                {
                  [
                    "Transfer forming",
                    "Progressive stamping",
                    "Precision forming",
                  ][i]
                }
              </p>
              <div className="line-oee">
                <strong>{pct(line.summary.oee)}</strong>
                <span className="muted small">OEE</span>
                <span
                  className={
                    line.summary.oee >= 0.85 ? "on-target" : "below-target"
                  }
                >
                  {line.summary.oee >= 0.85 ? "On target" : "Below target"}
                </span>
              </div>
              <div className="oee-track">
                <div
                  style={{ width: `${Math.min(100, line.summary.oee * 100)}%` }}
                />
                <span style={{ left: "85%" }} />
              </div>
              <div className="apq">
                {(["availability", "performance", "quality"] as const).map(
                  (k) => (
                    <div key={k}>
                      <span>{label(k)}</span>
                      <strong>{pct(line.summary[k])}</strong>
                    </div>
                  ),
                )}
              </div>
              <div className="line-card-footer">
                <span>{number(line.summary.good)} good parts</span>
              </div>
            </button>
          ))}
        </div>
      </section>
      <div className="two-column">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>OEE over time</h2>
              <p className="muted small">
                Transfer press · all observed shifts
              </p>
            </div>
            <span className="legend">
              <span />
              OEE
            </span>
          </div>
          <ErrorBox error={trend.error} />
          {trend.data && (
            <ChartFrame>
              <TrendChart rows={trend.data.trend} />
            </ChartFrame>
          )}
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Where time is lost</h2>
              <p className="muted small">
                Unplanned and changeover losses · all days
              </p>
            </div>
            <span className="unit">MINUTES</span>
          </div>
          <ErrorBox error={downtime.error} />
          {downtime.data && (
            <ChartFrame>
              <ParetoChart rows={downtime.data} />
            </ChartFrame>
          )}
        </section>
      </div>
      <section className="attention-strip">
        <div className="attention-icon">
          <Wrench size={21} />
        </div>
        <div>
          <h3>Keep tooling one step ahead</h3>
          <p>
            {alerts.length
              ? `${alerts.map((d) => d.die_id).join(", ")} flagged for maintenance review.`
              : "All dies currently within monitoring thresholds."}{" "}
            Human approval is required for every work order.
          </p>
        </div>
        <button className="secondary" onClick={onDies}>
          Review tooling
        </button>
      </section>
    </>
  );
}

function LineDetail({ lines, initial }: { lines: Line[]; initial: string }) {
  const [selected, setSelected] = useState(initial);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const range = from && to ? `&from=${from}&to=${to}` : "";
  const query = useQuery({
    queryKey: ["oee", selected, from, to],
    queryFn: () =>
      api<OeeResult>(
        `/lines/${selected}/oee${range ? "?" + range.slice(1) : ""}`,
      ),
  });
  const downtime = useQuery({
    queryKey: ["downtime", selected, from, to],
    queryFn: () => api<Loss[]>(`/downtime/pareto?line=${selected}${range}`),
  });
  const scrap = useQuery({
    queryKey: ["scrap", selected, from, to],
    queryFn: () => api<Loss[]>(`/scrap/pareto?line=${selected}${range}`),
  });
  return (
    <>
      <div className="filters">
        <label>
          Production line
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            {lines.map((l) => (
              <option key={l.id} value={l.id}>
                {l.id} · {l.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          From
          <input
            type="date"
            value={from}
            onChange={(e) => setFrom(e.target.value)}
          />
        </label>
        <label>
          To
          <input
            type="date"
            value={to}
            onChange={(e) => setTo(e.target.value)}
          />
        </label>
        <span className="small muted">
          All observed data when no dates selected
        </span>
      </div>
      <ErrorBox error={query.error} />
      {query.data && (
        <>
          <SummaryMetrics summary={query.data.summary} />
          <section className="panel">
            <div className="panel-heading">
              <h2>OEE by shift</h2>
              <span className="muted small">A 06–14 · B 14–22 · C 22–06</span>
            </div>
            <ChartFrame>
              <TrendChart rows={query.data.trend} />
            </ChartFrame>
          </section>
          <div className="two-column">
            <section className="panel">
              <div className="panel-heading">
                <h2>Downtime Pareto</h2>
              </div>
              {downtime.data && (
                <ChartFrame>
                  <ParetoChart rows={downtime.data} />
                </ChartFrame>
              )}
            </section>
            <section className="panel">
              <div className="panel-heading">
                <h2>Scrap Pareto</h2>
              </div>
              {scrap.data && (
                <ChartFrame>
                  <ParetoChart rows={scrap.data} unit="parts" />
                </ChartFrame>
              )}
            </section>
          </div>
          <section className="panel">
            <div className="panel-heading">
              <h2>Shift ledger</h2>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    {[
                      "Day",
                      "Shift",
                      "OEE",
                      "Availability",
                      "Performance",
                      "Quality",
                      "Good parts",
                      "Scrap",
                    ].map((s) => (
                      <th key={s}>{s}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {query.data.trend
                    .slice(-18)
                    .reverse()
                    .map((s: Shift) => (
                      <tr key={s.day + s.shift}>
                        <td>{s.day}</td>
                        <td>{s.shift}</td>
                        <td>
                          <strong>{pct(s.oee)}</strong>
                        </td>
                        <td>{pct(s.availability)}</td>
                        <td>{pct(s.performance)}</td>
                        <td>{pct(s.quality)}</td>
                        <td>{number(s.good)}</td>
                        <td>{number(s.scrap)}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </>
  );
}
function SummaryMetrics({ summary: s }: { summary: Summary }) {
  return (
    <section className="metrics-grid">
      <Metric
        title="OEE"
        value={pct(s.oee)}
        note="Availability × performance × quality"
      />
      <Metric
        title="GOOD PARTS"
        value={number(s.good)}
        note={`${number(s.scrap)} scrap parts`}
      />
      <Metric
        title="MTBF"
        value={s.mtbf_s === null ? "—" : `${(s.mtbf_s / 3600).toFixed(1)} h`}
        note="Operating time between failures"
      />
      <Metric
        title="MTTR"
        value={s.mttr_s === null ? "—" : `${(s.mttr_s / 60).toFixed(1)} min`}
        note="Mean time to repair"
      />
    </section>
  );
}

function Dies() {
  const query = useQuery({
    queryKey: ["dies"],
    queryFn: () => api<Die[]>("/dies"),
  });
  const [selected, setSelected] = useState("D100");
  const history = useQuery({
    queryKey: ["history", selected],
    queryFn: () => api<DieHistory>(`/dies/${selected}/history`),
  });
  return (
    <>
      <ErrorBox error={query.error} />
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Tooling register</h2>
            <p className="muted small">
              Life estimates use the observed stroke rate, with resets after
              maintenance.
            </p>
          </div>
          <span className="unit">6 DIES</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {[
                  "Die / part",
                  "Line",
                  "Strokes since service",
                  "Life remaining",
                  "Next service forecast",
                  "Condition",
                  "History",
                ].map((s) => (
                  <th key={s}>{s}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data?.map((d) => (
                <tr key={d.die_id}>
                  <td>
                    <strong>{d.die_id}</strong>
                    <small>{d.part_no}</small>
                  </td>
                  <td>{d.line}</td>
                  <td>
                    {number(d.since_maintenance)}{" "}
                    <span className="muted">/ {number(d.stroke_limit)}</span>
                  </td>
                  <td className="life-cell">
                    <Progress remaining={d.remaining_pct} />
                    <span>{d.remaining_pct.toFixed(0)}%</span>
                  </td>
                  <td>{d.forecast_at?.slice(0, 10) || "Awaiting rate"}</td>
                  <td>
                    <Badge value={d.wear_alert ? "WEAR_ALERT" : "HEALTHY"} />
                  </td>
                  <td>
                    <button
                      className="text-button"
                      onClick={() => setSelected(d.die_id)}
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>{selected} · vibration history</h2>
            <p className="muted small">
              EWMA detects persistent drift. Physical sharpening starts a new
              wear episode.
            </p>
          </div>
          <span className="unit">MM/S</span>
        </div>
        <ErrorBox error={history.error} />
        {history.data && (
          <ChartFrame>
            <WearChart history={history.data} />
          </ChartFrame>
        )}
      </section>
    </>
  );
}

function Orders({ role }: { role: string }) {
  const query = useQuery({
    queryKey: ["orders"],
    queryFn: () => api<Order[]>("/work-orders"),
  });
  const client = useQueryClient();
  const [audit, setAudit] = useState<unknown>(null);
  const mutation = useMutation({
    mutationFn: ({ id, action }: { id: number; action: string }) =>
      api<Order>(`/work-orders/${id}/${action}`, {}),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["orders"] });
      void client.invalidateQueries({ queryKey: ["dies"] });
    },
  });
  const actions: Record<string, string> = {
    OPEN: "approve",
    APPROVED: "start",
    IN_PROGRESS: "close",
  };
  return (
    <>
      <div className="info-banner">
        <ShieldCheck size={19} />
        {role === "viewer"
          ? "You are viewing work orders. Sign in as maintenance or admin to approve, start and close."
          : "Every change is audited. Closing a work order resets the die service counter."}
      </div>
      <ErrorBox error={query.error || mutation.error} />
      <section className="panel">
        <div className="panel-heading">
          <h2>Maintenance queue</h2>
          <span className="unit">HUMAN APPROVAL REQUIRED</span>
        </div>
        {query.data?.length === 0 ? (
          <Empty>
            No work orders. The pipeline creates them when wear or stroke
            thresholds are reached.
          </Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {[
                    "Work order",
                    "Die",
                    "Trigger",
                    "Created",
                    "Status",
                    "Action",
                    "Audit",
                  ].map((s) => (
                    <th key={s}>{s}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {query.data?.map((o) => (
                  <tr key={o.id}>
                    <td>
                      <strong>WO-{String(o.id).padStart(4, "0")}</strong>
                    </td>
                    <td>{o.die_id}</td>
                    <td>{label(o.reason)}</td>
                    <td>{o.created_at.slice(0, 10)}</td>
                    <td>
                      <Badge value={o.status} />
                    </td>
                    <td>
                      {actions[o.status] && (
                        <button
                          className="secondary"
                          disabled={role === "viewer" || mutation.isPending}
                          onClick={() =>
                            mutation.mutate({
                              id: o.id,
                              action: actions[o.status],
                            })
                          }
                        >
                          {label(actions[o.status])}
                        </button>
                      )}
                    </td>
                    <td>
                      <button
                        className="text-button"
                        onClick={() =>
                          void api(`/work-orders/${o.id}/audit`)
                            .then(setAudit)
                            .catch((e) => setAudit({ error: String(e) }))
                        }
                      >
                        View log
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {audit !== null && (
        <section className="panel audit">
          <div className="panel-heading">
            <h2>Audit log</h2>
            <button
              className="icon-button"
              aria-label="Close audit log"
              onClick={() => setAudit(null)}
            >
              <X size={18} />
            </button>
          </div>
          <pre>{JSON.stringify(audit, null, 2)}</pre>
        </section>
      )}
    </>
  );
}

function Quality() {
  const query = useQuery({
    queryKey: ["quality"],
    queryFn: () => api<DQ[]>("/data-quality"),
  });
  const rules: Record<string, number> = {};
  let accepted = 0,
    rejected = 0;
  query.data?.forEach((r) => {
    accepted += r.accepted;
    rejected += r.rejected;
    Object.entries(r.rules).forEach(
      ([k, v]) => (rules[k] = (rules[k] || 0) + v),
    );
  });
  const descriptions: Record<string, string> = {
    R01: "Schema",
    R02: "Physical ranges",
    R03: "Known die / part",
    R04: "Timestamp sanity",
    R05: "Duplicates",
  };
  return (
    <>
      <ErrorBox error={query.error} />
      <section className="metrics-grid three">
        <Metric
          title="ACCEPTED EVENTS"
          value={number(accepted)}
          note="Typed, validated silver records"
        />
        <Metric
          title="QUARANTINED EVENTS"
          value={number(rejected)}
          note="Raw messages retained for investigation"
        />
        <Metric
          title="ACCEPTANCE RATE"
          value={pct(
            accepted + rejected ? accepted / (accepted + rejected) : 0,
          )}
          note="Accepted / all received events"
        />
      </section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Rejections by rule</h2>
            <p className="muted small">
              First failing rule per event. Out-of-order valid events are
              accepted and reordered.
            </p>
          </div>
        </div>
        <ParetoChart
          rows={Object.entries(rules)
            .sort((a, b) => b[1] - a[1])
            .map(([k, v]) => ({ reason: `${k} ${descriptions[k]}`, value: v }))}
          unit="events"
        />
      </section>
      <section className="panel">
        <div className="panel-heading">
          <h2>Line & day report</h2>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {[
                  "Day",
                  "Line",
                  "Accepted",
                  "Rejected",
                  "Acceptance",
                  "Rules",
                ].map((s) => (
                  <th key={s}>{s}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data
                ?.slice(-30)
                .reverse()
                .map((r) => (
                  <tr key={r.day + r.line}>
                    <td>{r.day}</td>
                    <td>{r.line}</td>
                    <td>{number(r.accepted)}</td>
                    <td>{number(r.rejected)}</td>
                    <td>{pct(r.accepted / (r.accepted + r.rejected))}</td>
                    <td className="muted small">
                      {Object.entries(r.rules)
                        .map(([k, v]) => `${k}: ${v}`)
                        .join(" · ")}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Assistant({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.querySelector<HTMLTextAreaElement>("textarea")?.focus();
    return () => previous?.focus();
  }, []);
  const [question, setQuestion] = useState(
    "Which line had the lowest OEE last week and why?",
  );
  const mutation = useMutation({
    mutationFn: () => api<AssistantAnswer>("/assistant", { question }),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    mutation.mutate();
  };
  return (
    <div className="drawer-backdrop">
      <section
        ref={dialog}
        className="drawer"
        onKeyDown={(e) => {
          if (e.key === "Escape") onClose();
          if (e.key === "Tab") {
            const targets = Array.from(
              dialog.current?.querySelectorAll<HTMLElement>(
                "button:not(:disabled),textarea,summary",
              ) || [],
            );
            const first = targets[0],
              last = targets[targets.length - 1];
            if (e.shiftKey && document.activeElement === first) {
              e.preventDefault();
              last?.focus();
            } else if (!e.shiftKey && document.activeElement === last) {
              e.preventDefault();
              first?.focus();
            }
          }
        }}
        role="dialog"
        aria-modal="true"
        aria-labelledby="assistant-title"
      >
        <div className="panel-heading">
          <h2 id="assistant-title">
            <Bot size={22} />
            Plant assistant
          </h2>
          <button
            className="icon-button"
            aria-label="Close assistant"
            onClick={onClose}
          >
            <X size={20} />
          </button>
        </div>
        <p className="muted">
          Answers grounded in processed plant data. Tool results are always
          visible.
        </p>
        <form onSubmit={submit}>
          <label htmlFor="question">Ask about the plant</label>
          <textarea
            id="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={1000}
          />
          <button className="primary" disabled={mutation.isPending}>
            {mutation.isPending ? "Reading plant data…" : "Ask assistant"}
          </button>
        </form>
        <ErrorBox error={mutation.error} />
        {mutation.data && (
          <div className="assistant-answer">
            <Badge value="GROUNDED" />
            <p>{mutation.data.answer}</p>
            {mutation.data.tools.map((t, i) => (
              <details key={i} open>
                <summary>Tool used: {t.name}</summary>
                <pre>{JSON.stringify(t.result, null, 2)}</pre>
              </details>
            ))}
            <p className="small muted">
              Provider: {mutation.data.provider} · Read-only access
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
