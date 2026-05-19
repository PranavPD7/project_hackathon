export default function StatCard({ label, value, caption, tone = "default" }) {
  return (
    <article className={`stat-card tone-${tone}`}>
      <div className="stat-head">
        <p className="stat-label">{label}</p>
        <span className="stat-dot" />
      </div>
      <h3 className="stat-value">{value}</h3>
      <p className="stat-caption">{caption}</p>
    </article>
  );
}
