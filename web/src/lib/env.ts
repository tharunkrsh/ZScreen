/** Build-time switches. Vite replaces these at build time. */
export const IS_MOCK = import.meta.env.VITE_MOCK === '1';
export const IS_STATIC = import.meta.env.VITE_STATIC === '1';
export const WAITLIST_URL = import.meta.env.VITE_WAITLIST_URL?.trim() || null;
export const FEEDBACK_URL = import.meta.env.VITE_FEEDBACK_URL?.trim() || null;
