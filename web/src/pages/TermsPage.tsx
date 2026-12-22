import { useEffect } from 'react';

const SECTIONS: Array<{ title: string; body: string }> = [
  {
    title: 'What ZScreen is',
    body: 'ZScreen shows figures and ratios worked out automatically from the annual reports (Forms 10-K, 20-F and 40-F) that companies file with the US Securities and Exchange Commission. Figures stay in the currency each company reports in; nothing is converted.',
  },
  {
    title: 'Not advice',
    body: 'Nothing on ZScreen is investment, credit, legal or tax advice, or a recommendation to lend to, buy or sell anything. The financial risk profile and the strong / adequate / weak ratings are generic rules of thumb, not credit ratings, and they don’t assess business risk. Altman Z is a statistical distress indicator, not a probability of default.',
  },
  {
    title: 'Accuracy',
    body: 'Figures are extracted by software and can be wrong or incomplete: companies tag their filings differently, restate earlier years, and report unusual items. Market value is approximated from the public float on the 10-K cover; foreign filers have none, so their Altman score uses book equity. Check anything you rely on against the filing itself.',
  },
  {
    title: 'No warranty',
    body: 'ZScreen is provided as is, without warranties of any kind. To the extent the law allows, we are not liable for any loss arising from its use.',
  },
  {
    title: 'Your data',
    body: 'ZScreen has no accounts and no tracking cookies. If you join the waitlist, the form provider handles the email address you give.',
  },
  {
    title: 'Changes',
    body: 'These terms may change; the date below shows the latest version.',
  },
];

export function TermsPage() {
  useEffect(() => {
    document.title = 'Terms of use | ZScreen';
    return () => {
      document.title = 'ZScreen';
    };
  }, []);

  return (
    <article className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-semibold text-ink">Terms of use</h1>
      <div className="mt-5 space-y-5">
        {SECTIONS.map((s) => (
          <section key={s.title}>
            <h2 className="text-base font-semibold">{s.title}</h2>
            <p className="mt-1 max-w-prose leading-relaxed text-ink-2">{s.body}</p>
          </section>
        ))}
      </div>
      <p className="mt-6 text-sm text-ink-3">Last updated: 18 December 2026</p>
    </article>
  );
}
