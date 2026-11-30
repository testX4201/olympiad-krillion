export default function OlyMark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
      <circle cx="16" cy="16" r="13" />
      <path d="M16 5 L27.5 23.5 L4.5 23.5 Z" strokeLinejoin="round" />
      <path d="M16 5 L16 23.5" strokeWidth="1" opacity="0.7" />
      <circle cx="16" cy="16.2" r="1.7" fill="currentColor" stroke="none" />
    </svg>
  );
}
