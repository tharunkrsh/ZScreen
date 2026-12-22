import type { SVGProps } from 'react';
import type { Tone } from '../lib/ratings';

type P = SVGProps<SVGSVGElement>;

const base = (props: P): P => ({
  width: 16,
  height: 16,
  viewBox: '0 0 16 16',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.75,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true,
  focusable: false,
  ...props,
});

export const IconCheck = (p: P) => (
  <svg {...base(p)}>
    <circle cx="8" cy="8" r="6.25" />
    <path d="M5.25 8.2l1.9 1.9 3.6-3.8" />
  </svg>
);

export const IconMid = (p: P) => (
  <svg {...base(p)}>
    <circle cx="8" cy="8" r="6.25" />
    <path d="M5.25 8h5.5" />
  </svg>
);

export const IconAlert = (p: P) => (
  <svg {...base(p)}>
    <path d="M8 2.2l6.1 10.8H1.9L8 2.2z" />
    <path d="M8 6.6v2.9" />
    <path d="M8 11.4v.01" strokeWidth={2.2} />
  </svg>
);

export const IconNone = (p: P) => (
  <svg {...base(p)}>
    <circle cx="8" cy="8" r="6.25" strokeDasharray="2.4 2.2" />
  </svg>
);

export const IconInfo = (p: P) => (
  <svg {...base(p)}>
    <circle cx="8" cy="8" r="6.25" />
    <path d="M8 7.3v3.6" />
    <path d="M8 5.1v.01" strokeWidth={2.2} />
  </svg>
);

export const IconSearch = (p: P) => (
  <svg {...base(p)}>
    <circle cx="7" cy="7" r="4.5" />
    <path d="M10.4 10.4L14 14" />
  </svg>
);

export const IconChevron = (p: P) => (
  <svg {...base(p)}>
    <path d="M6 4l4 4-4 4" />
  </svg>
);

export const IconPrint = (p: P) => (
  <svg {...base(p)}>
    <path d="M4.5 6V2.5h7V6" />
    <rect x="2" y="6" width="12" height="5.5" rx="1.2" />
    <path d="M4.5 9.5h7V14h-7z" />
  </svg>
);

export const IconArrowDown = (p: P) => (
  <svg {...base(p)}>
    <path d="M8 2.5v11" />
    <path d="M3.5 9L8 13.5 12.5 9" />
  </svg>
);

export const IconExternal = (p: P) => (
  <svg {...base(p)}>
    <path d="M9.5 2.5h4v4" />
    <path d="M13.5 2.5L7.5 8.5" />
    <path d="M11.5 9.5v3a1 1 0 0 1-1 1h-7a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3" />
  </svg>
);

export const IconSun = (p: P) => (
  <svg {...base(p)}>
    <circle cx="8" cy="8" r="3" />
    <path d="M8 1.5v1.3M8 13.2v1.3M1.5 8h1.3M13.2 8h1.3M3.4 3.4l.9.9M11.7 11.7l.9.9M3.4 12.6l.9-.9M11.7 4.3l.9-.9" />
  </svg>
);

export const IconMoon = (p: P) => (
  <svg {...base(p)}>
    <path d="M13.2 9.6A5.6 5.6 0 0 1 6.4 2.8a5.6 5.6 0 1 0 6.8 6.8z" />
  </svg>
);

export const IconCopy = (p: P) => (
  <svg {...base(p)}>
    <rect x="5.5" y="5.5" width="8" height="8" rx="1.2" />
    <path d="M10.5 5.5V3.7a1.2 1.2 0 0 0-1.2-1.2H3.7a1.2 1.2 0 0 0-1.2 1.2v5.6a1.2 1.2 0 0 0 1.2 1.2h1.8" />
  </svg>
);

export const IconDownload = (p: P) => (
  <svg {...base(p)}>
    <path d="M8 2.5v8" />
    <path d="M4.8 7.6L8 10.8l3.2-3.2" />
    <path d="M2.8 13.5h10.4" />
  </svg>
);

export const IconRefresh = (p: P) => (
  <svg {...base(p)}>
    <path d="M13.5 8a5.5 5.5 0 1 1-1.6-3.9" />
    <path d="M13.5 2.5v3h-3" />
  </svg>
);

export const IconSpark = (p: P) => (
  <svg {...base(p)}>
    <path d="M8 1.8l1.4 3.6 3.8 1.2-3.8 1.3L8 11.6 6.6 7.9 2.8 6.6l3.8-1.2z" />
    <path d="M12.5 11l.6 1.5 1.4.5-1.4.5-.6 1.5-.6-1.5-1.4-.5 1.4-.5z" />
  </svg>
);

export function ToneIcon({ tone, ...p }: P & { tone: Tone }) {
  if (tone === 'strong') return <IconCheck {...p} />;
  if (tone === 'adequate') return <IconMid {...p} />;
  if (tone === 'weak') return <IconAlert {...p} />;
  return <IconNone {...p} />;
}
