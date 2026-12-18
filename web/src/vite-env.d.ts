/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" serves fixture data instead of calling the API (see `npm run dev:mock`). */
  readonly VITE_MOCK?: string;
  /** "1" reads pre-built JSON from /data instead of the API (see `npm run build:static`). */
  readonly VITE_STATIC?: string;
  /** Optional waitlist link shown in place of AI commentary on the static site. */
  readonly VITE_WAITLIST_URL?: string;
  readonly VITE_FEEDBACK_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
