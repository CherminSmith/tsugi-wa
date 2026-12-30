import type { Reason } from '../api'
import Picture from './Picture'

/** Why we recommend it. Without a concrete reason, the generic text of its section. */
export default function ReasonText({ reason, generic }: { reason: Reason | null; generic: string }) {
  if (!reason) return <p className="reason">{generic}</p>

  const [first, second] = reason.anime
  return (
    <div className="reason">
      <div className="reason-covers">
        {reason.anime.map((a) => (
          <Picture key={a.id} url={a.picture} />
        ))}
      </div>
      <p>
        {reason.type === 'votes' ? 'Lo recomiendan fans de ' : 'Suele gustar a fans de '}
        <strong>{first.name}</strong>
        {second && (
          <>
            {' '}
            y <strong>{second.name}</strong>
          </>
        )}
      </p>
    </div>
  )
}
