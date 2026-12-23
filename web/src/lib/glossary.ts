/**
 * One-line plain explanations of the finance terms the page uses, shown on hover or tap.
 * Written for someone who isn't from finance: what the number is, and which way is good.
 */
export const GLOSSARY: Record<string, string> = {
  // Groups
  Leverage: 'How much the company owes compared with what it earns. Lower is safer.',
  Coverage: 'How easily profit pays the yearly interest bill. Higher is safer.',
  Liquidity: 'Whether short-term assets can meet bills and debt due within a year. Higher is safer.',
  Profitability: 'How much of its revenue the company keeps as profit. Higher is better.',
  'Cash flow': 'How much cash the business generates after investment. Higher is better.',

  // Ratios
  'Debt / EBITDA': 'Total debt divided by a year’s operating earnings (EBITDA): roughly how many years of earnings the debt equals. Lower is safer.',
  'Net debt / EBITDA': 'Debt minus cash, divided by a year’s operating earnings (EBITDA). Lower is safer; below zero means more cash than debt.',
  'Debt / capital': 'Debt as a share of all the money funding the company (debt plus shareholders’ equity). Lower is safer.',
  'EBITDA / interest': 'How many times a year’s earnings before depreciation (EBITDA) could pay that year’s interest bill. Higher is safer.',
  'EBIT / interest': 'Interest cover: how many times a year’s operating profit could pay that year’s interest bill. Higher is safer; below 1× means profit doesn’t cover the interest.',
  'Interest cover': 'How many times a year’s operating profit could pay that year’s interest bill. Higher is safer; below 1× means profit doesn’t cover the interest.',
  'Current ratio': 'Short-term assets (cash, receivables, stock) divided by obligations due within a year. Above 1× means they cover them.',
  'Quick ratio': 'Like the current ratio, but without inventory, which can be slow to turn into cash. Higher is safer.',
  'Cash / short-term debt': 'Cash and short-term investments divided by debt due within a year. Above 1× means cash could repay it.',
  'EBITDA margin': 'Earnings before interest, tax, depreciation and amortisation as a share of revenue. Higher is better.',
  'Operating margin': 'Operating profit as a share of revenue: what’s left after running the business. Higher is better.',
  'Return on assets': 'Net profit divided by total assets: how hard the company’s assets work. Higher is better.',
  'Revenue growth': 'Change in revenue on the year before.',
  'FCF / debt': 'Free cash flow divided by total debt: the share of debt a year’s spare cash could repay. Higher is safer.',
  'FCF margin': 'Free cash flow as a share of revenue. Higher is better.',

  // Terms in figures and text
  'Credit profile': 'ZScreen’s own view of financial strength, from debt, interest cover and liquidity in the latest accounts. Not a credit rating.',
  Revenue: 'What the company sold in the year.',
  EBIT: 'Earnings before interest and tax: operating profit.',
  'EBIT (operating income)': 'Earnings before interest and tax: the profit from running the business, before paying interest and tax.',
  'Interest expense': 'The interest charged on the company’s debt for the year.',
  'Current assets': 'Cash and other assets expected to turn into cash within a year, such as receivables and inventory.',
  'Current liabilities': 'Bills, wages, tax and debt due within a year.',
  'Retained earnings': 'Profit the company has kept over its life instead of paying out as dividends.',
  EBITDA: 'Earnings before interest, tax, depreciation and amortisation: operating profit with the non-cash charges added back. A rough measure of cash earnings.',
  'Free cash flow': 'Cash from operations minus capital expenditure: the cash left to repay debt, pay dividends or save.',
  'Net debt': 'Total debt minus cash and short-term investments.',
  'Debt due within two years': 'Debt principal the company must repay or refinance in the next two years, from the maturity table in its debt note.',
  'Debt due within a year': 'Debt the company must repay or refinance within twelve months of the year end.',
  'Debt due soon': 'Debt principal falling due in the next year or two, which the company must repay or refinance.',
  'Operating cash flow': 'Cash the business generated from its operations during the year.',
  'Capital expenditure': 'Spending on property, plant and equipment.',
  'Altman Z': 'A bankruptcy-risk score combining four or five ratios, depending on the version. Above the safe line is low risk; below the distress line is high risk.',
  'Risk profile': 'A six-step scale of financial risk, from minimal to highly leveraged, based on debt against earnings and cash flow. Not a credit rating.',
  // UK and US wording in the practice accounts
  Turnover: 'The UK word for revenue: what the company sold in the year.',
  'Operating profit': 'Profit from running the business, before interest and tax (EBIT).',
  'Operating income': 'Profit from running the business, before interest and tax (EBIT).',
  'Profit for the year': 'Profit after interest and tax: what’s left for shareholders.',
  'Net income': 'Profit after interest and tax: what’s left for shareholders.',
  'Net cash from operating activities': 'Cash the business generated from its operations during the year.',
  'Cash from operations': 'Cash the business generated from its operations during the year.',
  'Purchase of fixed assets': 'Spending on property, plant and equipment (capital expenditure).',
  'Capital expenditures': 'Spending on property, plant and equipment.',
  'Shareholders’ funds': 'The UK term for book equity: assets minus liabilities.',
  'Stockholders’ equity': 'Book equity: assets minus liabilities.',
  'Cash at bank': 'Cash and deposits the company can use straight away.',
  'Cash and equivalents': 'Cash and deposits the company can use straight away.',
  Borrowings: 'Loans and bonds the company owes, excluding leases.',
  'Total debt': 'Loans and bonds the company owes. It includes finance leases where the company reports them in the same figure.',
  'Creditors due within one year': 'The UK term for current liabilities: bills, wages, tax and debt due within a year.',
  'Finance costs': 'The interest charged on the company’s debt for the year.',
  'Dividends paid': 'Cash paid to the owners during the year.',
  'New shares sold': 'Cash raised from investors in return for a stake in the company.',
  Stock: 'Goods held for sale, and the materials to make them. Part of current assets.',
  Inventory: 'Goods held for sale, and the materials to make them. Part of current assets.',
  'Owed by customers (trade debtors)': 'Sales the company has made but not yet been paid for. Part of current assets.',
  'Accounts receivable': 'Sales the company has made but not yet been paid for. Part of current assets.',
  'Of which, gain on property sold': 'The price received for the property, less its value in the accounts. It is included in the profit line above and won’t happen again next year.',
  'Cash from property sold': 'The full price received for the property. Free cash flow doesn’t include it.',
  'Sector median': 'The middle value among comparable companies in the same industry.',
  Quartile: 'Comparable companies split into four equal groups, from top (best) to bottom (worst).',
};

/** The explanation for a term, or null when there isn't one. */
export function explain(term: string): string | null {
  return GLOSSARY[term] ?? null;
}

function currencyName(code: string): string {
  try {
    return new Intl.DisplayNames(['en-GB'], { type: 'currency' }).of(code) ?? code;
  } catch {
    return code;
  }
}

/** What "IFRS, in GBP" means: the accounting rules and the currency. */
export function explainAccounts(accounting: string, currency: string): string {
  const rules =
    accounting === 'IFRS'
      ? 'IFRS is the set of accounting rules used in the UK, Europe and most other countries. US companies use a different set, US GAAP, so some figures aren’t defined in quite the same way.'
      : 'US GAAP is the set of accounting rules US companies use. Most other countries use IFRS, so some figures aren’t defined in quite the same way.';
  const name = currencyName(currency);
  return `${rules} The figures are in the currency the company reports in, ${name === currency ? currency : `${name} (${currency})`}. Nothing is converted.`;
}

/** What the filing is, for the "20-F filed" label. */
export function explainFiling(form: string): string {
  const what = form.startsWith('20-F')
    ? 'The 20-F is the annual report that companies based outside the US file with the SEC, the US markets regulator, when their shares trade there. It does the same job as a US company’s 10-K.'
    : form.startsWith('40-F')
      ? 'The 40-F is the annual report that larger Canadian companies file with the SEC, the US markets regulator, when their shares trade in the US. It does the same job as a US company’s 10-K.'
      : 'The 10-K is the annual report that US-listed companies file with the SEC, the US markets regulator, with their full accounts.';
  return `${what} This is the date it was filed; the link opens it on the SEC’s website.`;
}
