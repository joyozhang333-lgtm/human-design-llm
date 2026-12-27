import { defineConfig, loadEnv, type HtmlTagDescriptor, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

const apiProxyTarget = process.env.VITE_API_PROXY_TARGET ?? "http://127.0.0.1:8000";
const authProxyTarget = process.env.VITE_AUTH_PROXY_TARGET ?? "http://127.0.0.1:3014";

function publicOrigin(value?: string) {
  if (!value?.trim()) return "";
  const invalid = new Error("VITE_SITE_URL must be a public HTTP(S) origin without a path, query, fragment or credentials.");
  let url: URL;
  try {
    url = new URL(value.trim());
  } catch {
    throw invalid;
  }
  if (!/^https?:$/.test(url.protocol) || url.href !== url.origin + "/" || !/^[a-z0-9.:\[\]-]+$/.test(url.hostname)) {
    throw invalid;
  }
  return url.origin;
}

// Keep the canonical, social preview and sitemap scoped to this deployment.
function publicPages(origin: string): Plugin {
  const pages = ["/", "/guide/"];
  return {
    name: "public-pages",
    transformIndexHtml(html, { filename }) {
      const guide = filename.replace(/\\/g, "/").endsWith("/guide/index.html");
      const path = guide ? pages[1] : pages[0];
      const title = html.match(/<title>([^<]+)<\/title>/)?.[1];
      const description = html.match(/<meta name="description" content="([^"]+)"/)?.[1];
      if (!title || !description) throw new Error("Missing title or description in " + filename);
      const url = origin ? origin + path : undefined;
      const image = origin ? origin + "/share.png" : undefined;
      const graph = {
        "og:locale": "zh_CN",
        "og:site_name": "人类图",
        "og:type": guide ? "article" : "website",
        "og:title": title,
        "og:description": description,
        ...(url && image ? {
          "og:url": url, "og:image": image, "og:image:type": "image/png",
          "og:image:width": "1200", "og:image:height": "630", "og:image:alt": "人类图排盘与解读，九中心示意图"
        } : {})
      };
      const tags: HtmlTagDescriptor[] = Object.entries(graph).map(([property, content]) => ({
        tag: "meta", attrs: { property, content }
      }));
      if (url) tags.push({ tag: "link", attrs: { rel: "canonical", href: url } });
      tags.push(
        { tag: "meta", attrs: { name: "twitter:card", content: image ? "summary_large_image" : "summary" } },
        {
          tag: "script", attrs: { type: "application/ld+json" },
          children: JSON.stringify({
            "@context": "https://schema.org",
            "@type": guide ? "Article" : "WebApplication",
            name: guide ? "第一次看人类图" : "人类图排盘与解读",
            ...(guide ? { headline: title } : { applicationCategory: "LifestyleApplication", operatingSystem: "Any" }),
            description, inLanguage: "zh-CN", url, image
          }).replace(/</g, "\\u003c")
        }
      );
      return tags;
    },
    generateBundle() {
      const sitemap = origin ? "Sitemap: " + origin + "/sitemap.xml\n" : "";
      this.emitFile({ type: "asset", fileName: "robots.txt", source: "User-agent: *\nAllow: /\n" + sitemap });
      if (!origin) return;
      const locations = pages.map(path => "  <url><loc>" + origin + path + "</loc></url>").join("\n");
      this.emitFile({
        type: "asset", fileName: "sitemap.xml",
        source: '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + locations + "\n</urlset>\n"
      });
    }
  };
}

export default defineConfig(({ mode }) => ({
  plugins: [react(), publicPages(publicOrigin(loadEnv(mode, process.cwd(), "VITE_SITE_URL").VITE_SITE_URL))],
  build: { rollupOptions: { input: ["index.html", "guide/index.html"] } },
  server: {
    port: 5173,
    proxy: {
      "/api/auth": { target: authProxyTarget, changeOrigin: true, headers: { Host: "guichu.chat" } },
      "/api": apiProxyTarget
    }
  }
}));
