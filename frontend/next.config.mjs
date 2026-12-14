// Production: static export (frontend/out) served by FastAPI, so one service deploys everything.
// Development (npm run dev, :3000): proxy /api to the FastAPI server on :8000.
const dev = process.env.NODE_ENV === 'development';
const API = process.env.API_ORIGIN || 'http://127.0.0.1:8000';

export default dev
  ? { rewrites: async () => ['api', 'static/img'].map(p => ({ source: `/${p}/:path*`, destination: `${API}/${p}/:path*` })) }
  : { output: 'export', trailingSlash: true };
