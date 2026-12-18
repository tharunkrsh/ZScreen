import { Fragment } from 'react';

/** Text with Altman's Z'' shown as a monospaced Z″, so the double prime never reads as a quote mark. */
export function ZText({ text }: { text: string }) {
  const parts = text.split(/Z(?:''|"|″)/);
  if (parts.length === 1) return <>{text}</>;
  return (
    <>
      {parts.map((p, i) => (
        <Fragment key={i}>
          {i > 0 && <span className="zname">Z{'″'}</span>}
          {p}
        </Fragment>
      ))}
    </>
  );
}
