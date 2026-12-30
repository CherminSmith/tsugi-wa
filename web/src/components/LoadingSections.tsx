/** Empty cards with the final shape, so the page doesn't jump when the data arrives. */
export default function LoadingSections() {
  return (
    <div role="status">
      <span className="visually-hidden">Leyendo tu lista…</span>
      {[0, 1].map((section) => (
        <div className="section" key={section} aria-hidden="true">
          <div className="skeleton skeleton-title" />
          <div className="rail">
            {[0, 1, 2, 3, 4].map((card) => (
              <div className="skeleton poster" key={card} />
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
