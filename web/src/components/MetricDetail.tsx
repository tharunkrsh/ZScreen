import { capitalise, DERIVED_FIELDS, fieldLabel, formatMoney, formatMoneyFull, thresholdsInWords } from '../lib/format';
import type { FieldKey, Metric } from '../types';
import { HistoryChart } from './HistoryChart';
import { QuartileStrip } from './SectorPlacement';

function SourceTag({ metric, field }: { metric: Metric; field: FieldKey }) {
  const tag = metric.sources[field];
  if (tag) return <code className="break-all font-mono text-[0.75rem] text-ink-2">{tag}</code>;
  const derived = DERIVED_FIELDS[field];
  return <span className="text-[0.75rem] italic text-ink-3">{derived ?? 'Not reported in the filing'}</span>;
}

/** Expanded view of one ratio: formula, inputs with sources, thresholds and history. */
export function MetricDetail({ metric }: { metric: Metric }) {
  const inputs = Object.entries(metric.inputs) as Array<[FieldKey, number | null]>;
  return (
    <div className="grid gap-6 px-1 pb-4 pt-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="space-y-4 text-sm">
        <div>
          <h4 className="text-xs text-ink-3">Formula</h4>
          <p className="mt-0.5 text-ink">{metric.formula}</p>
        </div>
        <div>
          <h4 className="text-xs text-ink-3">Thresholds</h4>
          <p className="mt-0.5 text-ink">{thresholdsInWords(metric)}</p>
        </div>
        {metric.sector && <QuartileStrip s={metric.sector} display={metric.display} />}
        {inputs.length > 0 && (
          <div>
            <h4 className="text-xs text-ink-3">Inputs, latest year</h4>
            <table className="mt-1 w-full border-collapse text-left">
              <thead className="sr-only">
                <tr>
                  <th scope="col">Item</th>
                  <th scope="col">Value</th>
                  <th scope="col">Source tag</th>
                </tr>
              </thead>
              <tbody>
                {inputs.map(([field, value]) => (
                  <tr key={field} className="border-t border-rule align-top first:border-t-0">
                    <th scope="row" className="py-1.5 pr-3 font-normal text-ink">
                      {fieldLabel(field)}
                    </th>
                    <td className="num whitespace-nowrap py-1.5 pr-3 text-right font-medium text-ink" title={formatMoneyFull(value)}>
                      {value === null ? <span className="font-normal text-ink-3">Not reported</span> : formatMoney(value)}
                    </td>
                    <td className="py-1.5">
                      <SourceTag metric={metric} field={field} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {metric.note && (
          <p className="rounded-md bg-na-soft px-3 py-2 text-ink-2">
            <span className="font-semibold text-ink">Note: </span>
            {capitalise(metric.note)}
          </p>
        )}
      </div>
      <div className="min-w-0">
        <h4 className="text-xs text-ink-3">History</h4>
        <div className="mt-1">
          <HistoryChart metric={metric} />
        </div>
      </div>
    </div>
  );
}
