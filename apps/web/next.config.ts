import type { NextConfig } from "next";

const isStaticExport = process.env.SYNOPTIX_STATIC_EXPORT === "1";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  transpilePackages: ["@synoptix/ui", "@synoptix/api-client", "@synoptix/types"],
  images: { unoptimized: true },
  ...(isStaticExport ? { output: "export" as const } : {}),
};

export default nextConfig;
