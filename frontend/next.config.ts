import type { NextConfig } from "next";

// Le front ne parle jamais directement à l'API : tout passe par ce proxy,
// ce qui évite le CORS en prod et fonctionne en Docker (service "backend")
// comme en local hors Docker (localhost).
const backendUrl = process.env.BACKEND_URL ?? "http://backend:8020";

const nextConfig: NextConfig = {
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
