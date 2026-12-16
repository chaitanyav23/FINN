import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  outputFileTracingRoot: __dirname,
  async rewrites() {
    const useLocalProxy =
      process.env.VERCEL !== '1' &&
      (process.env.NODE_ENV === 'development' || Boolean(process.env.LOCAL_API_PROXY));
    if (!useLocalProxy) {
      return [];
    }
    const target = process.env.LOCAL_API_PROXY || 'http://127.0.0.1:8000';
    return [
      {
        source: '/api/:path*',
        destination: `${target}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
