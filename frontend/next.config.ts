import type { NextConfig } from "next";

// Le front ne parle jamais directement à l'API : tout passe par ce proxy,
// ce qui évite le CORS en prod et fonctionne en Docker (service "backend")
// comme en local hors Docker (localhost).
const backendUrl = process.env.BACKEND_URL ?? "http://backend:8020";

const nextConfig: NextConfig = {
  experimental: {
    // la synthèse IA locale peut dépasser la minute (chargement du modèle) :
    // sans cela le proxy coupe la connexion et le navigateur reçoit un 500
    proxyTimeout: 180_000,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
