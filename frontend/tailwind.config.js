/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Warm gallery neutrals + a single restrained accent.
        paper: "#F6F4EF", // page
        canvas: "#FCFBF8", // raised surfaces
        ink: "#1B1A17", // primary text / near-black
        graphite: "#726C63", // secondary text
        mute: "#A69F93", // tertiary / captions
        line: "#E4DFD5", // hairline borders
        sand: "#EDE9E0", // subtle fills
        accent: "#B4542E", // terracotta — used sparingly
        sage: "#5E6B55", // "keep" affirmative
      },
      fontFamily: {
        display: ['"Fraunces"', "Georgia", "serif"],
        sans: ['"Inter"', "ui-sans-serif", "system-ui", "sans-serif"],
      },
      letterSpacing: {
        eyebrow: "0.18em",
      },
      boxShadow: {
        soft: "0 1px 2px rgba(27,26,23,0.04), 0 12px 28px -18px rgba(27,26,23,0.28)",
        lift: "0 2px 6px rgba(27,26,23,0.06), 0 30px 60px -28px rgba(27,26,23,0.40)",
      },
      borderRadius: {
        xl2: "14px",
      },
    },
  },
  plugins: [],
};
