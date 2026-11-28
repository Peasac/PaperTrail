/** Render "3 × 10^8" as 3 × 10<sup>8</sup> (question text and options). */
export function sup(text: string) {
  return text.split(/(10\^-?\d+)/g).map((p, i) =>
    /^10\^/.test(p) ? (
      <span key={i}>
        10<sup>{p.slice(3)}</sup>
      </span>
    ) : (
      <span key={i}>{p}</span>
    ),
  );
}
