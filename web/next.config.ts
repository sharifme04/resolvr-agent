import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const DEFAULT_API_ORIGIN = "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // The browser talks to one origin only, so the session cookie stays first-party.
  rewrites: async () => [
    {
      source: "/v1/:path*",
      destination: `${process.env.RESOLVR_API_ORIGIN ?? DEFAULT_API_ORIGIN}/v1/:path*`,
    },
  ],
};

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

export default withNextIntl(nextConfig);
