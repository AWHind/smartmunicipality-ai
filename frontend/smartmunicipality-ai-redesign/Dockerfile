# syntax=docker/dockerfile:1
# check=skip=SecretsUsedInArgOrEnv
#
# Frontend SmartMunicipality-AI : Next.js 16 (App Router), serveur Node « standalone ».
#
# Construit par docker-compose.yml (racine du dépôt). Construction seule, depuis CE dossier :
#   docker build -t smartmunicipality-frontend:compose \
#     --build-arg NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co \
#     --build-arg NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<clé publishable> .
#
# Appels à l'API : le navigateur appelle /api/backend/... (même origine que le frontend) et le
# serveur Next.js relaie vers BACKEND_INTERNAL_URL (http://backend:8000 : nom du service Docker,
# joignable uniquement sur le réseau interne). Pour un appel direct depuis le navigateur, passer
# plutôt NEXT_PUBLIC_API_BASE_URL=http://<hôte>:<port> et BACKEND_INTERNAL_URL vide.
#
# Les variables NEXT_PUBLIC_* sont INCORPORÉES au build (code navigateur) : ce sont des valeurs
# PUBLIQUES (chemin de l'API, URL Supabase, clé publishable/anon). D'où la
# directive check=skip ci-dessus. Ne jamais passer de clé service-role / secrète : elle serait
# lisible par tout visiteur. Aucun fichier .env n'entre dans l'image (.dockerignore).
# La compilation télécharge les polices Google (next/font) : accès réseau requis au build.

ARG NODE_IMAGE=node:22-alpine

# ----------------------------------------------------------------------------- dépendances
FROM ${NODE_IMAGE} AS deps
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
# Versions exactes du package-lock (binaires linux-musl inclus) ; aucun script d'audit réseau.
RUN npm ci --no-audit --no-fund

# ----------------------------------------------------------------------------- build
FROM ${NODE_IMAGE} AS build
WORKDIR /app
ARG NEXT_PUBLIC_API_BASE_URL=/api/backend
ARG BACKEND_INTERNAL_URL=http://backend:8000
ARG NEXT_PUBLIC_SUPABASE_URL
ARG NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
ARG NEXT_PUBLIC_MAX_UPLOAD_MB=15
ENV NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production \
    NEXT_OUTPUT=standalone \
    NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL} \
    BACKEND_INTERNAL_URL=${BACKEND_INTERNAL_URL} \
    NEXT_PUBLIC_SUPABASE_URL=${NEXT_PUBLIC_SUPABASE_URL} \
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=${NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY} \
    NEXT_PUBLIC_MAX_UPLOAD_MB=${NEXT_PUBLIC_MAX_UPLOAD_MB}
# Un build de production exige Supabase (AUTH_MODE=local y est ignoré, lib/auth-mode.ts).
RUN test -n "$NEXT_PUBLIC_API_BASE_URL" || { echo "NEXT_PUBLIC_API_BASE_URL manquant" >&2; exit 1; }; \
    test -n "$NEXT_PUBLIC_SUPABASE_URL" || { echo "NEXT_PUBLIC_SUPABASE_URL manquant" >&2; exit 1; }; \
    test -n "$NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY" || { echo "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY manquant" >&2; exit 1; }
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# ----------------------------------------------------------------------------- exécution
FROM ${NODE_IMAGE} AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
# Serveur autonome + fichiers statiques ; code en lecture seule (propriété root).
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
# Seul le cache Next.js est inscriptible par l'utilisateur d'exécution (non root, uid 1000).
RUN mkdir -p .next/cache && chown node:node .next/cache
USER node
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]

CMD ["node", "server.js"]
