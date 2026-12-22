import { Fragment } from 'react';

/** Text with Altman's Z'' and Z' shown as a monospaced Z″ / Z′, so a prime never reads as a quote mark. */
export function ZText({ text }: { text: string }) {
  const parts = text.split(/(Z(?:''|"|″|'|′))/);
  if (parts.length === 1) return <>{text}</>;
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <span key={i} className="zname">
            {/^Z(''|"|″)$/.test(p) ? 'Z″' : 'Z′'}
          </span>
        ) : (
          <Fragment key={i}>{p}</Fragment>
        ),
      )}
    </>
  );
}
