// Select source samples across the entire original span, including both edges.
export function sampleAxis(width, cap) {
  const count = Math.min(width, cap);
  return Array.from({length: count}, (_, index) => Math.round(index * (width - 1) / (count - 1)));
}
