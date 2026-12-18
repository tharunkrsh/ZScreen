/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" serves fixture data instead of calling the API (see `npm run dev:mock`). */
  readonly VITE_MOCK?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
