export function Icon({ name, size = 19 }: { name: string; size?: number }) {
  const paths: Record<string, string> = {
    search: "M20 20l-5.5-5.5 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0",
    sequence: "M4 7h10m-2-3 3 3-3 3M20 17H10m2-3-3 3 3 3",
    qa: "M4 4h16v12H9l-5 4z",
    library: "M3 7h5l2-3h6l2 3h3v13H3z",
    plus: "M12 5v14M5 12h14",
    play: "M8 4l12 8-12 8z",
    options: "M3 7h5m5 0h8M3 17h10m5 0h3M9 4v6m6 4v6",
    film: "M3 4h18v16H3zM7 4v16m10-16v16M3 9h4m-4 6h4m10-6h4m-4 6h4",
    close: "M5 5l14 14M19 5 5 19",
  };
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}
