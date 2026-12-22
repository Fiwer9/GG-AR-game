// Only punctuation between words. Preserve hyphenated words, signs, URLs and IDs.
export function prose(value: string | null | undefined) {
  return (value ?? "").replace(/(\S)[ \t\u00a0]+(?:--?|[‒–—―])[ \t\u00a0]+(?=\S)/gu, "$1 — ")
}
