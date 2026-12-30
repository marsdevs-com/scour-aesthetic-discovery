/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Sampled from scour.design: warm greige on white, terracotta accent.
        paper: "#F4F2EC", // page
        canvas: "#FFFFFF", // raised surfaces
        sand: "#EFEDE8", // alt sections / subtle fills
        ink: "#1A1714", // primary text / near-black warm
        graphite: "#3B3A38", // secondary text
        mute: "#8E887C", // tertiary / captions
        line: "#E2DFD8", // hairline borders
        taupe: "#CBC7BD", // greige fill (Scour "Join now" button)
        accent: "#C6613F", // Scour terracotta (favicon mark)
        sage: "#6E7257", // affirmative
      },
      fontFamily: {
        display: ['"Playfair Display"', "Georgia", "serif"],
        sans: ['"Montserrat"', "ui-sans-serif", "system-ui", "sans-serif"],
      },
      letterSpacing: {
        eyebrow: "0.14em",
        wide: "0.22em",
      },
      boxShadow: {
        soft: "0 1px 2px rgba(26,23,20,0.03), 0 18px 40px -26px rgba(26,23,20,0.22)",
        lift: "0 2px 6px rgba(26,23,20,0.05), 0 34px 60px -30px rgba(26,23,20,0.32)",
      },
      borderRadius: {
        // Scour uses sharp corners; keep radii minimal.
        xl2: "2px",
      },
    },
  },
  plugins: [],
};
