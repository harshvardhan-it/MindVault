import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  if (mode === "production" && !env.VITE_API_URL) {
    throw new Error(
      "VITE_API_URL is required for a production build. Set it to the backend URL " +
        "(e.g. https://mindvault-api-app.onrender.com), or use `npm run dev` for local development."
    );
  }

  return {
    plugins: [react()],
    server: {
      port: 5173,
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: "./src/test/setup.ts",
    },
  };
});
