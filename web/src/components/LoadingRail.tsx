/** Empty cards with the final shape, so the page doesn't jump when the data arrives. */
export default function LoadingRail() {
  return (
    <div role="status">
      <span className="visually-hidden">Looking for recommendations…</span>
      <div className="rail" aria-hidden="true">
        {[0, 1, 2, 3, 4].map((card) => (
          <div className="skeleton poster" key={card} />
        ))}
      </div>
    </div>
  )
}
