const { resolve } = require("path");
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      "~": resolve(__dirname, "./node_modules/"),
      core: resolve(__dirname, "../../themes/core/assets/js/"),
      vue: "@vue/compat"
    }
  },
  build: {
    manifest: "manifest.json",
    outDir: "staticAssets",
    rollupOptions: {
      output: {
        manualChunks: {
          echarts: ["echarts", "zrender"]
        }
      },
      input: {
        "js/main": resolve(__dirname, "assets/js/main.js"),
        "js/userChallenge": resolve(__dirname, "assets/js/userChallenge.js"),      
        "js/userChallengeRead": resolve(__dirname, "assets/js/userChallengeRead.js"),              
        "js/config" : resolve(__dirname,"assets/js/config.js"),
        "js/adminChallenges" : resolve(__dirname,"assets/js/adminChallenges.js"),
        "js/adminChallengeAuthors" : resolve(__dirname,"assets/js/adminChallengeAuthors.js")
      }
    }
  }
});
