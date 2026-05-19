import { useState } from "react";
import { api, formatDate, safeError } from "../lib/api";

export default function MemoryPage() {
  const [tab, setTab] = useState("search");
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [threshold, setThreshold] = useState(0.8);
  const [blockerQuery, setBlockerQuery] = useState("");
  const [results, setResults] = useState([]);
  const [message, setMessage] = useState(null);

  const search = async () => {
    if (!query.trim()) {
      setMessage({ type: "error", text: "Enter a search query." });
      return;
    }
    try {
      const response = await api.post("/memory/search", {
        query,
        top_k: Number(topK),
      });
      setResults(response.data?.results || []);
      setMessage({
        type: "ok",
        text: `Found ${(response.data?.results || []).length} similar chunks.`,
      });
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Memory search failed"),
      });
    }
  };

  const detectRecurring = async () => {
    if (!blockerQuery.trim()) {
      setMessage({ type: "error", text: "Describe the blocker first." });
      return;
    }
    try {
      const response = await api.post("/memory/recurring-blockers", null, {
        params: { query: blockerQuery, threshold },
      });
      setResults(response.data?.similar_blockers || []);
      setMessage({
        type: "ok",
        text: `Found ${(response.data?.similar_blockers || []).length} similar blockers.`,
      });
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Recurring blocker detection failed"),
      });
    }
  };

  return (
    <section className="stack">
      <div className="tabs">
        <button
          className={tab === "search" ? "active" : ""}
          onClick={() => setTab("search")}
        >
          Semantic Search
        </button>
        <button
          className={tab === "recurring" ? "active" : ""}
          onClick={() => setTab("recurring")}
        >
          Recurring Blocker Detector
        </button>
      </div>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>
          {message.text}
        </div>
      )}

      {tab === "search" && (
        <article className="panel stack">
          <h3>Search transcript memory</h3>
          <div className="row">
            <input
              placeholder="Search query"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <input
              type="number"
              min="1"
              max="20"
              value={topK}
              onChange={(e) => setTopK(e.target.value)}
            />
            <button className="solid-btn" onClick={search}>
              Search
            </button>
          </div>
        </article>
      )}

      {tab === "recurring" && (
        <article className="panel stack">
          <h3>Recurring blocker detector</h3>
          <textarea
            placeholder="Describe blocker"
            value={blockerQuery}
            onChange={(e) => setBlockerQuery(e.target.value)}
          />
          <div className="row">
            <input
              type="number"
              min="0.5"
              max="1"
              step="0.05"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
            <button className="solid-btn" onClick={detectRecurring}>
              Detect patterns
            </button>
          </div>
        </article>
      )}

      <article className="panel">
        <h3>Results</h3>
        <div className="stack">
          {results.map((item, index) => (
            <div key={index} className="panel" style={{ padding: 14 }}>
              <p style={{ margin: "0 0 8px" }}>
                {item.meeting_title || "Unknown meeting"} |{" "}
                {formatDate(item.meeting_date)} | Similarity{" "}
                {(item.similarity * 100).toFixed(1)}%
              </p>
              <p style={{ margin: 0, color: "#c9d7d0" }}>{item.chunk_text}</p>
            </div>
          ))}
        </div>
      </article>
    </section>
  );
}
