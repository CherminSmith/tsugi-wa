// How we write each type of anime. What isn't here is shown in capital letters: OVA, ONA...

const TYPES: Record<string, string> = {
  tv: 'TV series',
  tv_short: 'TV short',
  movie: 'Movie',
  special: 'Special',
  tv_special: 'TV special',
}

export const typeName = (type: string) => TYPES[type] ?? type.toUpperCase()
