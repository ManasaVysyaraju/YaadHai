// One small line-icon set, so the buttons look the same on every phone.
const PATHS = {
  home: "M4 11.5 12 5l8 6.5V19a1.5 1.5 0 0 1-1.5 1.5H15v-5.5H9v5.5H5.5A1.5 1.5 0 0 1 4 19z",
  moments: "M7 4.5h10A2.5 2.5 0 0 1 19.5 7v7L14 19.5H7A2.5 2.5 0 0 1 4.5 17V7A2.500 2.500 0 0 1 7 4.5zM14 19.500V16a2 2 0 0 1 2-2h3.500M8.500 9h7M8.500 12.500h4",
  calendar: "M6.500 6h11A2.500 2.500 0 0 1 20 8.500v9a2.500 2.500 0 0 1-2.500 2.500h-11A2.500 2.500 0 0 1 4 17.500v-9A2.500 2.500 0 0 1 6.500 6zM4 10.500h16M8.500 3.500V7M15.500 3.500V7M8 14.5h2.500",
  chat: "M6.5 5h11A2.5 2.5 0 0 1 20 7.5v6a2.5 2.5 0 0 1-2.5 2.500H12l-4.500 4v-4h-1A2.500 2.500 0 0 1 4 13.500v-6A2.500 2.500 0 0 1 6.500 5zM8.500 9h7M8.500 12h4",
  plus: "M12 5v14M5 12h14",
  phone: "M6.500 4h2.700l1.600 4-2 1.600a11 11 0 0 0 5.600 5.600l1.600-2 4 1.600v2.700A2.500 2.500 0 0 1 17.300 20 13.500 13.500 0 0 1 4 6.700 2.500 2.500 0 0 1 6.500 4z",
  mic: "M12 4a2.800 2.800 0 0 1 2.800 2.800v4.700a2.800 2.800 0 0 1-5.600 0V6.800A2.800 2.800 0 0 1 12 4zM6.500 11.500a5.500 5.500 0 0 0 11 0M12 17v3.500",
  upload: "M12 15.500V5M7.500 9 12 4.5 16.500 9M5 15.500V18a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-2.500",
  document: "M7 4h7l4.5 4.5V18a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM14 4v4.500h4.500M8.500 12.500h6.500M8.500 16h4",
  left: "M14.5 6l-6 6 6 6",
  right: "M9.500 6l6 6-6 6",
};

export function Icon({ name, size = 24 }) {
  return (
    <svg
      className="icon"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
