type Props<Name extends string> = {
  label: string // for people who use a screen reader
  options: { name: Name; label: string }[]
  selected: Name
  onSelect: (name: Name) => void
  className: string
}

/** A row of buttons where one is always chosen. */
export default function Tabs<Name extends string>({
  label,
  options,
  selected,
  onSelect,
  className,
}: Props<Name>) {
  return (
    <nav className={className} aria-label={label}>
      {options.map((option) => (
        <button
          key={option.name}
          type="button"
          aria-pressed={option.name === selected}
          onClick={() => onSelect(option.name)}
        >
          {option.label}
        </button>
      ))}
    </nav>
  )
}
