
import { useCallback, useEffect, useMemo, useState } from "react";

import { incidentApi } from "./services/api";

import "./App.css";

const STATUS_FLOW = {
  received: ["investigating"],
  investigating: ["identified"],
  identified: ["mitigating", "investigating"],
  mitigating: ["resolved", "investigating"],
  resolved: [],
};

const SEVERITIES = ["low", "medium", "high", "critical"];

const EMPTY_FORM = {
  title: "",
  description: "",
  service: "",
  severity: "medium",
};

function formatDate(value) {
  if (!value) return "Unknown";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Unknown";

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatFinding(value) {
  if (typeof value === "string") return value;

  if (value && typeof value === "object") {
    return (
      value.description ||
      value.recommendation ||
      value.action ||
      JSON.stringify(value)
    );
  }

  return String(value);
}

function InvestigationList({ title, items }) {
  return (
    <div className="investigation-subsection">
      <h5>{title}</h5>

      {Array.isArray(items) && items.length > 0 ? (
        <ul>
          {items.map((item, index) => (
            <li key={index}>{formatFinding(item)}</li>
          ))}
        </ul>
      ) : (
        <p className="muted-text">No information available.</p>
      )}
    </div>
  );
}

function App() {
  const [incidents, setIncidents] = useState([]);
  const [selectedIncident, setSelectedIncident] = useState(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const [investigating, setInvestigating] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [investigationHistory, setInvestigationHistory] = useState([]);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  // Load incidents from the backend.
  const loadIncidents = useCallback(async (showLoader = true) => {
    if (showLoader) setLoading(true);

    setError("");

    try {
      const data = await incidentApi.getIncidents(100, 0);

      setIncidents(data);

      setSelectedIncident((current) => {
        if (!current) return null;

        return data.find((item) => item.id === current.id) || null;
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  // Initial data loading.
  useEffect(() => {
    let ignore = false;

    async function fetchInitialIncidents() {
      try {
        const data = await incidentApi.getIncidents(100, 0);

        if (ignore) return;

        setIncidents(data);

        setSelectedIncident((current) => {
          if (!current) return null;

          return data.find((item) => item.id === current.id) || null;
        });
      } catch (err) {
        if (!ignore) {
          setError(err.message);
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    }

    fetchInitialIncidents();

    return () => {
      ignore = true;
    };
  }, []);

  // Load investigation history whenever the selected incident changes.
  useEffect(() => {
    const incidentId = selectedIncident?.id;

    if (!incidentId) {
      setInvestigationHistory([]);
      setLoadingHistory(false);
      return;
    }

    let ignore = false;

    async function loadHistory() {
      setLoadingHistory(true);
      setInvestigationHistory([]);

      try {
        const history =
          await incidentApi.getInvestigationHistory(incidentId);

        if (!ignore) {
          setInvestigationHistory(
            Array.isArray(history) ? history : []
          );
        }
      } catch (err) {
        if (!ignore) {
          setError(`Unable to load investigation history: ${err.message}`);
        }
      } finally {
        if (!ignore) {
          setLoadingHistory(false);
        }
      }
    }

    loadHistory();

    return () => {
      ignore = true;
    };
  }, [selectedIncident?.id]);

  // Dashboard statistics.
  const stats = useMemo(() => {
    const total = incidents.length;

    const resolved = incidents.filter(
      (item) => item.status === "resolved"
    ).length;

    const critical = incidents.filter(
      (item) => item.severity === "critical"
    ).length;

    const active = total - resolved;

    return { total, active, resolved, critical };
  }, [incidents]);

  // Search and filters.
  const filteredIncidents = useMemo(() => {
    const query = search.trim().toLowerCase();

    return incidents.filter((item) => {
      const matchesSearch =
        !query ||
        (item.title || "").toLowerCase().includes(query) ||
        (item.service || "").toLowerCase().includes(query) ||
        (item.id || "").toLowerCase().includes(query);

      const matchesStatus =
        statusFilter === "all" || item.status === statusFilter;

      const matchesSeverity =
        severityFilter === "all" || item.severity === severityFilter;

      return matchesSearch && matchesStatus && matchesSeverity;
    });
  }, [incidents, search, statusFilter, severityFilter]);

  // Create incident.
  async function handleCreateIncident(event) {
    event.preventDefault();

    setSubmitting(true);
    setError("");
    setSuccess("");

    try {
      const created = await incidentApi.createIncident(form);

      setIncidents((current) => [created, ...current]);
      setSelectedIncident(created);
      setForm(EMPTY_FORM);
      setShowCreateForm(false);
      setSuccess("Incident created successfully.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  // Update incident lifecycle status.
  async function handleStatusUpdate(nextStatus) {
    if (!selectedIncident || updatingStatus) return;

    setUpdatingStatus(true);
    setError("");
    setSuccess("");

    try {
      const updated = await incidentApi.updateIncidentStatus(
        selectedIncident.id,
        nextStatus
      );

      setIncidents((current) =>
        current.map((item) =>
          item.id === updated.id ? updated : item
        )
      );

      setSelectedIncident(updated);
      setSuccess(`Incident status changed to ${nextStatus}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setUpdatingStatus(false);
    }
  }


  // Run AI investigation and retrieve the persisted result.
  async function handleInvestigation() {
    if (!selectedIncident || investigating) return;

    const incidentId = selectedIncident.id;

    setInvestigating(true);
    setError("");
    setSuccess("");

    try {
      const result = await incidentApi.investigateIncident(incidentId);

      if (result.investigation_status === "root_cause_analysis_completed") {
        setSuccess("AI investigation completed and saved successfully.");
      } else {
        setError(
          result.errors?.join(" ") ||
          `Investigation finished with status: ${result.investigation_status}`
        );
      }
    } catch (err) {
      setError(err.message);
    } finally {
      try {
        const history =
          await incidentApi.getInvestigationHistory(incidentId);

        setInvestigationHistory(
          Array.isArray(history) ? history : []
        );
      } catch (historyError) {
        console.error(
          "Unable to refresh investigation history:",
          historyError
        );
      }

      setInvestigating(false);
    }
  }


  // Refresh incidents.
  async function handleRefresh() {
    setRefreshing(true);
    setSuccess("");

    await loadIncidents(false);
  }

  // Select incident.
  function selectIncident(incident) {
    setSelectedIncident(incident);
    setError("");
    setSuccess("");
  }

  const nextStatuses = selectedIncident
    ? STATUS_FLOW[selectedIncident.status] || []
    : [];

  const latestInvestigation = investigationHistory[0];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">R</div>

          <div>
            <h1>ResolveAI</h1>
            <span>INCIDENT OPERATIONS</span>
          </div>
        </div>

        <div className="sidebar-label">WORKSPACE</div>

        <nav className="navigation">
          <a className="nav-item active" href="#overview">
            <span>▦</span> Overview
          </a>

          <a className="nav-item" href="#incidents">
            <span>◈</span> Incidents
            <span className="nav-count">{stats.total}</span>
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="connection-card">
            <span className="connection-dot" />

            <div>
              <strong>API connection</strong>
              <small>Connected to ResolveAI</small>
            </div>
          </div>

          <div className="sidebar-footer">
            ResolveAI · Development v0.2.0
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <div className="breadcrumb">Workspace / Overview</div>
            <h2>Incident Overview</h2>
            <p>Monitor and manage your engineering incidents.</p>
          </div>

          <div className="topbar-actions">
            <button
              className="button button-secondary"
              onClick={handleRefresh}
              disabled={refreshing || loading}
            >
              {refreshing ? "Refreshing..." : "↻ Refresh"}
            </button>

            <button
              className="button button-primary"
              onClick={() => {
                setError("");
                setSuccess("");
                setShowCreateForm(true);
              }}
            >
              + New incident
            </button>
          </div>
        </header>

        {error && (
          <div className="alert alert-error" role="alert">
            <span>{error}</span>
            <button onClick={() => setError("")}>×</button>
          </div>
        )}

        {success && (
          <div className="alert alert-success" role="status">
            <span>{success}</span>
            <button onClick={() => setSuccess("")}>×</button>
          </div>
        )}

        <section id="overview" className="stats-grid">
          <StatCard
            label="Total incidents"
            value={stats.total}
            detail="Incidents retrieved from API"
            icon="▦"
            color="blue"
          />

          <StatCard
            label="Active incidents"
            value={stats.active}
            detail="Not yet resolved"
            icon="◷"
            color="orange"
          />

          <StatCard
            label="Resolved incidents"
            value={stats.resolved}
            detail="Successfully resolved"
            icon="✓"
            color="green"
          />

          <StatCard
            label="Critical incidents"
            value={stats.critical}
            detail="Require close attention"
            icon="!"
            color="red"
          />
        </section>

        <section id="incidents" className="workspace-grid">
          <div className="panel incidents-panel">
            <div className="panel-header">
              <div>
                <h3>Incidents</h3>
                <p>Review and manage reported incidents.</p>
              </div>

              <span className="record-count">
                {filteredIncidents.length} records
              </span>
            </div>

            <div className="filters">
              <input
                className="search-input"
                type="search"
                placeholder="Search title, service or ID..."
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />

              <select
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
                aria-label="Filter by status"
              >
                <option value="all">All statuses</option>

                {Object.keys(STATUS_FLOW).map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </select>

              <select
                value={severityFilter}
                onChange={(event) => setSeverityFilter(event.target.value)}
                aria-label="Filter by severity"
              >
                <option value="all">All severities</option>

                {SEVERITIES.map((severity) => (
                  <option key={severity} value={severity}>
                    {severity}
                  </option>
                ))}
              </select>
            </div>

            {loading ? (
              <div className="empty-state">
                <div className="loading-spinner" />
                <p>Loading incidents from ResolveAI...</p>
              </div>
            ) : filteredIncidents.length === 0 ? (
              <div className="empty-state">
                <div className="empty-icon">◈</div>
                <h4>No incidents found</h4>

                <p>
                  {incidents.length === 0
                    ? "Create your first incident to get started."
                    : "Try changing your search or filters."}
                </p>
              </div>
            ) : (
              <div className="table-wrapper">
                <table className="incident-table">
                  <thead>
                    <tr>
                      <th>INCIDENT</th>
                      <th>SEVERITY</th>
                      <th>CATEGORY</th>
                      <th>STATUS</th>
                      <th>CREATED</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredIncidents.map((incident) => (
                      <tr
                        key={incident.id}
                        className={
                          selectedIncident?.id === incident.id
                            ? "selected-row"
                            : ""
                        }
                        onClick={() => selectIncident(incident)}
                      >
                        <td>
                          <div className="incident-title">
                            {incident.title}
                          </div>

                          <div className="incident-service">
                            {incident.service}
                          </div>
                        </td>

                        <td>
                          <span
                            className={`severity severity-${incident.severity}`}
                          >
                            {incident.severity}
                          </span>
                        </td>

                        <td>
                          <span className="category-label">
                            {incident.category}
                          </span>
                        </td>

                        <td>
                          <span
                            className={`status status-${incident.status}`}
                          >
                            {incident.status}
                          </span>
                        </td>

                        <td className="date-cell">
                          {formatDate(incident.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <aside className="panel detail-panel">
            {!selectedIncident ? (
              <div className="detail-empty">
                <div className="empty-icon">◉</div>
                <h3>Incident details</h3>
                <p>Select an incident from the list to inspect its details.</p>
              </div>
            ) : (
              <>
                <div className="detail-heading">
                  <div>
                    <span className="detail-eyebrow">INCIDENT DETAILS</span>
                    <h3>{selectedIncident.title}</h3>
                  </div>

                  <span
                    className={`severity severity-${selectedIncident.severity}`}
                  >
                    {selectedIncident.severity}
                  </span>
                </div>

                <div className="detail-id">
                  ID: {selectedIncident.id}
                </div>

                <div className="detail-section">
                  <h4>Incident information</h4>

                  <DetailRow
                    label="Service"
                    value={selectedIncident.service}
                  />

                  <DetailRow
                    label="Category"
                    value={selectedIncident.category}
                  />

                  <DetailRow
                    label="Status"
                    value={selectedIncident.status}
                  />

                  <DetailRow
                    label="Created"
                    value={formatDate(selectedIncident.created_at)}
                  />
                </div>

                <div className="detail-section">
                  <h4>Description</h4>

                  <p className="description-text">
                    {selectedIncident.description}
                  </p>
                </div>

                <div className="detail-section classification-section">
                  <h4>Classification evidence</h4>

                  <div className="classification-category">
                    <span className="category-indicator" />
                    {selectedIncident.category}
                  </div>

                  <p className="explanation">
                    {selectedIncident.classification_details?.explanation ||
                      "No classification explanation available."}
                  </p>

                  <div className="evidence-label">MATCHED KEYWORDS</div>

                  <div className="keyword-list">
                    {(
                      selectedIncident.classification_details
                        ?.matched_keywords || []
                    ).length > 0 ? (
                      selectedIncident.classification_details.matched_keywords.map(
                        (keyword, index) => (
                          <span className="keyword" key={`${keyword}-${index}`}>
                            {keyword}
                          </span>
                        )
                      )
                    ) : (
                      <span className="muted-text">
                        No matching keywords
                      </span>
                    )}
                  </div>

                  {selectedIncident.classification_details?.scores?.length >
                    0 && (
                      <>
                        <div className="evidence-label">CATEGORY SCORES</div>

                        {selectedIncident.classification_details.scores.map(
                          ([category, score]) => (
                            <div className="score-row" key={category}>
                              <span>{category}</span>
                              <strong>{score}</strong>
                            </div>
                          )
                        )}
                      </>
                    )}

                  {selectedIncident.classification_details?.tied_categories
                    ?.length > 0 && (
                      <p className="muted-text">
                        Tied categories:{" "}
                        {selectedIncident.classification_details.tied_categories.join(
                          ", "
                        )}
                      </p>
                    )}
                </div>

                {/* AI investigation */}
                <div className="detail-section investigation-section">
                  <h4>AI root cause investigation</h4>

                  <p className="muted-text">
                    Analyze this incident using ResolveAI's AI-powered
                    investigation workflow.
                  </p>

                  <button
                    className="button button-primary investigation-button"
                    onClick={handleInvestigation}
                    disabled={investigating || loadingHistory}
                  >
                    {investigating
                      ? "Investigating..."
                      : "Run AI investigation"}
                  </button>

                  {loadingHistory ? (
                    <p className="muted-text">
                      Loading investigation history...
                    </p>
                  ) : investigationHistory.length === 0 ? (
                    <p className="muted-text">
                      No previous investigation available for this incident.
                    </p>
                  ) : (
                    <div className="investigation-history">
                      <div className="investigation-history-heading">
                        <h4>Investigation history</h4>
                        <span className="record-count">
                          {investigationHistory.length} records
                        </span>
                      </div>

                      {investigationHistory.map((item, index) => {
                        const confidence = Number(item.confidence);

                        return (
                          <article
                            className="investigation-result"
                            key={item.id || index}
                          >
                            <div className="investigation-result-header">
                              <strong>
                                Investigation #{investigationHistory.length - index}
                              </strong>

                              <span className="category-label">
                                {item.investigation_status ||
                                  item.status ||
                                  "Completed"}
                              </span>
                            </div>

                            <div className="investigation-confidence">
                              <span>Confidence</span>
                              <strong>
                                {Number.isFinite(confidence)
                                  ? `${Math.round(confidence * 100)}%`
                                  : "Not available"}
                              </strong>
                            </div>

                            <h5>Root cause analysis</h5>

                            <p className="description-text">
                              {item.root_cause ||
                                "No root cause details available."}
                            </p>

                            <InvestigationList
                              title="Hypotheses"
                              items={item.hypotheses}
                            />

                            <InvestigationList
                              title="Evidence"
                              items={item.evidence}
                            />

                            <InvestigationList
                              title="Missing evidence"
                              items={item.missing_evidence}
                            />

                            <InvestigationList
                              title="Recommended actions"
                              items={item.recommended_actions}
                            />

                            {Array.isArray(item.errors) &&
                              item.errors.length > 0 && (
                                <InvestigationList
                                  title="Investigation warnings"
                                  items={item.errors}
                                />
                              )}

                            <p className="muted-text">
                              Created: {formatDate(item.created_at)}
                            </p>
                          </article>
                        );
                      })}
                    </div>
                  )}

                  {latestInvestigation && (
                    <p className="muted-text">
                      Latest investigation:{" "}
                      {formatDate(latestInvestigation.created_at)}
                    </p>
                  )}
                </div>

                {/* Lifecycle management */}
                <div className="detail-section lifecycle-section">
                  <h4>Lifecycle management</h4>

                  <p className="muted-text">
                    Available next transitions
                  </p>

                  {nextStatuses.length > 0 ? (
                    <div className="transition-buttons">
                      {nextStatuses.map((nextStatus) => (
                        <button
                          key={nextStatus}
                          className="button button-primary transition-button"
                          disabled={updatingStatus}
                          onClick={() => handleStatusUpdate(nextStatus)}
                        >
                          {updatingStatus
                            ? "Updating..."
                            : `Move to ${nextStatus}`}
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p className="resolved-note">
                      This incident is resolved. No further transitions are
                      available.
                    </p>
                  )}
                </div>
              </>
            )}
          </aside>
        </section>

        <footer className="app-footer">
          <span>ResolveAI Incident Operations</span>
          <span>Data provided by your FastAPI backend</span>
        </footer>
      </main>

      {/* Create incident modal */}
      {showCreateForm && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setShowCreateForm(false);
            }
          }}
        >
          <div className="modal">
            <div className="modal-header">
              <div>
                <span className="detail-eyebrow">INCIDENT MANAGEMENT</span>
                <h3>Create new incident</h3>
                <p>Submit an incident to the ResolveAI backend.</p>
              </div>

              <button
                className="close-button"
                onClick={() => setShowCreateForm(false)}
                aria-label="Close form"
              >
                ×
              </button>
            </div>

            <form onSubmit={handleCreateIncident}>
              <label htmlFor="title">Incident title</label>

              <input
                id="title"
                type="text"
                minLength={5}
                maxLength={200}
                required
                placeholder="e.g. Database connection timeout"
                value={form.title}
                onChange={(event) =>
                  setForm({ ...form, title: event.target.value })
                }
              />

              <label htmlFor="description">Description</label>

              <textarea
                id="description"
                minLength={10}
                maxLength={2000}
                rows={4}
                required
                placeholder="Describe the incident and its impact..."
                value={form.description}
                onChange={(event) =>
                  setForm({ ...form, description: event.target.value })
                }
              />

              <label htmlFor="service">Affected service</label>

              <input
                id="service"
                type="text"
                minLength={2}
                maxLength={100}
                required
                placeholder="e.g. payment-service"
                value={form.service}
                onChange={(event) =>
                  setForm({ ...form, service: event.target.value })
                }
              />

              <label htmlFor="severity">Severity</label>

              <select
                id="severity"
                value={form.severity}
                onChange={(event) =>
                  setForm({ ...form, severity: event.target.value })
                }
              >
                {SEVERITIES.map((severity) => (
                  <option key={severity} value={severity}>
                    {severity.charAt(0).toUpperCase() + severity.slice(1)}
                  </option>
                ))}
              </select>

              <div className="form-note">
                Category and classification evidence will be generated by
                the existing backend classifier.
              </div>

              <div className="modal-actions">
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => setShowCreateForm(false)}
                  disabled={submitting}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="button button-primary"
                  disabled={submitting}
                >
                  {submitting ? "Creating..." : "Create incident"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value, detail, icon, color }) {
  return (
    <article className="stat-card">
      <div className={`stat-icon ${color}`}>{icon}</div>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      <div className="stat-detail">{detail}</div>
    </article>
  );
}

function DetailRow({ label, value }) {
  return (
    <div className="detail-row">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

export default App;