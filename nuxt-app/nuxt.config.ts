// https://nuxt.com/docs/api/configuration/nuxt-config
import tailwindcss from "@tailwindcss/vite";

export default defineNuxtConfig({
	compatibilityDate: "2025-07-15",
	devtools: { enabled: true },
	css: ["~/assets/css/main.css"],
	vite: {
		plugins: [tailwindcss()],
	},
	runtimeConfig: {
		python: process.env.PYTHON_BIN || "python3",
		agentDir: process.env.AGENT_DIR || "",
		dataDir: process.env.DATA_DIR || "",
	},
	app: { head: { title: "Audit de dépôt", htmlAttrs: { lang: "fr" } } },
});
