import {defineConfig} from "vite";
import tailwind from "@tailwindcss/vite";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";

const backend = process.env.KISAN_DEV_API || "http://localhost:8000";
const publicAssets = ["/", "/manifest.webmanifest", "/assets/logo.svg",
  "/assets/icon-192.png", "/assets/icon-512.png", "/assets/farm-card-illustrations.webp",
  "/assets/farm-nearby.webp", "/assets/afacadflux.woff2", "/assets/instrumentsans.woff2"];

function offlineShell() {
  return {
    name: "kisan-offline-shell",
    apply: "build",
    generateBundle(_, bundle) {
      const template = readFileSync(new URL("./src/sw.template.js", import.meta.url), "utf-8");
      const assets = [...publicAssets, ...Object.keys(bundle).filter(key => key.startsWith("assets/")).map(key => "/" + key)];
      const version = createHash("sha256")
        .update(template).update(JSON.stringify(assets)).update(readFileSync(new URL("./index.html", import.meta.url)));
      for (const asset of publicAssets.slice(1)) {
        version.update(readFileSync(resolve("public", asset.slice(1))));
      }
      this.emitFile({
        type: "asset", fileName: "sw.js",
        source: template.replace("__CACHE_NAME__", "kisan-shell-" + version.digest("hex").slice(0, 16))
          .replace("__BUILD_ASSETS__", JSON.stringify(assets)),
      });
    },
  };
}

export default defineConfig({
  plugins: [tailwind(), offlineShell()],
  server: {
    fs: {allow: [resolve("..")]},
    proxy: {"/api": backend, "/languages.json": backend},
  },
  build: {target: "es2022"},
});
