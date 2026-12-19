import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import zqry from '../fixtures/zqry.json';
import type { CompanyProfile, Metric, SectorPlacement } from '../types';
import { MetricDetail } from './MetricDetail';
import { MetricRow } from './MetricRow';

const qry = zqry as unknown as CompanyProfile;
const placement: SectorPlacement = {
  group: 'Pharmaceutical preparations',
  level: 'industry',
  n: 61,
  median: 2.1,
  top: 1.2,
  bottom: 3.4,
  median_display: '2.1x',
  top_display: '1.2x',
  bottom_display: '3.4x',
  quartile: 4,
  quartile_label: 'bottom quartile',
  summary: 'Sector median 2.1x · bottom quartile of 61 in Pharmaceutical preparations',
};
const metric: Metric = { ...qry.metrics[0]!, sector: placement };

describe('sector comparison', () => {
  it('adds a sector line to the metric row', () => {
    const html = renderToStaticMarkup(<MetricRow metric={metric} />);
    expect(html).toContain('Sector median');
    expect(html).toContain('bottom quartile');
    expect(html).toContain('Pharmaceutical preparations');
  });

  it('shows no sector line without a placement', () => {
    const html = renderToStaticMarkup(<MetricRow metric={{ ...metric, sector: null }} />);
    expect(html).not.toContain('Sector median');
  });

  it('marks the quarter in the detail strip, worst on the left', () => {
    const html = renderToStaticMarkup(<MetricDetail metric={metric} />);
    expect(html).toContain('61 companies in Pharmaceutical preparations');
    expect(html).toContain('Context only');
    expect(html).toContain('Bottom-quartile boundary 3.4x, median 2.1x, top-quartile boundary 1.2x');
  });
});
