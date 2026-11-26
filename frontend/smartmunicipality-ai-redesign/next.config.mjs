/** @type {import('next').NextConfig} */
const isDevelopment = process.env.NODE_ENV === 'development'

// Docker Compose : le navigateur appelle /api/backend/... sur l'origine du frontend et le serveur
// Next.js relaie vers l'API sur le réseau Docker interne (http://backend:8000). L'API n'a donc pas
// besoin d'être joignable depuis le navigateur. Valeur lue au BUILD (argument du Dockerfile) ;
// sans elle (développement local), aucune réécriture n'est déclarée.
const backendInternalUrl = (process.env.BACKEND_INTERNAL_URL ?? '').trim().replace(/\/+$/, '')

const nextConfig = {
  distDir: isDevelopment ? '.next-dev' : '.next',
  // Serveur Node autonome pour l'image Docker uniquement (NEXT_OUTPUT=standalone dans le
  // Dockerfile) ; `next dev` / `next build` / `next start` locaux restent inchangés.
  ...(process.env.NEXT_OUTPUT === 'standalone' ? { output: 'standalone' } : {}),
  ...(backendInternalUrl
    ? {
        async rewrites() {
          return [{ source: '/api/backend/:path*', destination: `${backendInternalUrl}/:path*` }]
        },
        experimental: {
          // Une inférence CPU peut dépasser le délai par défaut (30 s) du relais : même limite que
          // le client (PREDICT_TIMEOUT_MS = 120 s).
          proxyTimeout: 120_000,
          // Avec proxy.ts, Next.js ne transmet que les 10 premiers Mo d'un corps de requête : un
          // envoi de 10 à 15 Mo (MAX_UPLOAD_MB) restait bloqué. Limite = taille maximale d'image
          // + 1 Mo pour l'enveloppe multipart ; au-delà, l'API répond 413 comme en accès direct.
          proxyClientMaxBodySize: ((Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB) || 15) + 1) * 1024 * 1024,
        },
      }
    : {}),
  images: {
    unoptimized: true,
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Strict-Transport-Security', value: 'max-age=63072000' },
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
        ],
      },
    ]
  },
}

export default nextConfig
