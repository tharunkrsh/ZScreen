import katex from 'katex';
import 'katex/dist/katex.min.css';

/** A typeset formula. Only ever given formulas written in this codebase, with our own figures. */
export function Tex({ children }: { children: string }) {
  const html = katex.renderToString(children, { displayMode: true, throwOnError: false });
  return <div className="overflow-x-auto overflow-y-hidden text-ink" dangerouslySetInnerHTML={{ __html: html }} />;
}
