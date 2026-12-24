import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, "../backend", ["FEATURES", "AI_ENABLED", "APP_TZ"]);
  const clientEnv = loadEnv(mode, process.cwd(), "VITE_");
  const features = clientEnv.VITE_FEATURES ?? env.FEATURES ?? "";
  const enabled = features.split(",").map(name => name.trim());
  const aiEnabled = clientEnv.VITE_AI_ENABLED ?? env.AI_ENABLED ?? "false";
  // The browser uses the same calendar day as the measurement service.
  return {
    plugins: [react()],
    define: {
      "import.meta.env.VITE_FEATURES": JSON.stringify(enabled.join(",")),
      "import.meta.env.GYMTRACKER_CHARTS": enabled.includes("charts"),
      "import.meta.env.GYMTRACKER_VOLUME": enabled.includes("volume"),
      "import.meta.env.GYMTRACKER_WEIGHT_HISTORY": enabled.includes("weight_history"),
      "import.meta.env.GYMTRACKER_RECORDS": enabled.includes("records"),
      "import.meta.env.GYMTRACKER_ACHIEVEMENTS": enabled.includes("achievements"),
      "import.meta.env.GYMTRACKER_PROFILE_PROGRESS": enabled.includes("profile_progress"),
      "import.meta.env.GYMTRACKER_FRIENDS": enabled.includes("friends"),
      "import.meta.env.GYMTRACKER_GROUPS": enabled.includes("groups"),
      "import.meta.env.GYMTRACKER_NOTIFICATIONS": enabled.includes("notifications") &&
        (enabled.includes("achievements") || enabled.includes("friends")),
      "import.meta.env.GYMTRACKER_PRIVACY": enabled.includes("privacy"),
      "import.meta.env.GYMTRACKER_ADMIN": enabled.includes("admin"),
      "import.meta.env.GYMTRACKER_EXERCISE_SEARCH": enabled.includes("exercise_search"),
      "import.meta.env.GYMTRACKER_EXERCISE_DETAILS": enabled.includes("exercise_details"),
      "import.meta.env.GYMTRACKER_PROGRAM_DELETE": enabled.includes("program_delete"),
      "import.meta.env.GYMTRACKER_WORKOUT_EDIT": enabled.includes("workout_edit"),
      "import.meta.env.GYMTRACKER_WORKOUT_DELETE": enabled.includes("workout_delete"),
      "import.meta.env.GYMTRACKER_HISTORY_FILTERS": enabled.includes("history_filters"),
      "import.meta.env.GYMTRACKER_REMEMBER_ME": enabled.includes("remember_me"),
      "import.meta.env.GYMTRACKER_APP_TZ": JSON.stringify(env.APP_TZ ?? "Europe/Moscow"),
      "import.meta.env.GYMTRACKER_AI": /^(1|true|t|yes|y|on)$/i.test(aiEnabled),
    },
    server: {
      proxy: { "/api/v1": { target: process.env.GYMTRACKER_API_TARGET ?? "http://127.0.0.1:8000" } },
    },
  };
});
