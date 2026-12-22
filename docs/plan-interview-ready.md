# ZScreen: interview-ready plan

Agreed in the grilling of 20–22 December 2026. All eight steps were built and deployed on 22 December 2026.

## Goal

Someone who sees one screenshot and a short description understands ZScreen's value within
10 seconds. That covers two kinds of reader:

- **Candidates** for credit roles, who should see that it helps them prepare.
- **Recruiters**, who should see a real, finished product. They are hiring in the UK for product,
  data science, founder associate, engineering and strategy roles, and most aren't from finance.

## Positioning (settled)

- **Product line:** "Credit walkthroughs and timed practice cases for credit and finance
  interviews, completely free."
- **One line underneath** (home page and README): "Built for credit analyst, rating agency and
  leveraged finance interviews."
- **Two modes:**
  - **Company walkthroughs:** real companies.
  - **Practice cases:** made-up companies, timed like the real test.
- **Audiences:**
  - UK candidates first.
  - US candidates equally, mainly through Reddit.
  - Recruiters through the GitHub README and one line on the CV. No LinkedIn post.
- **Two descriptions:**
  - "Prepare faster" for candidates.
  - "What I built and why" for recruiters.
- **Lead benefit:** knowing what each number means.
- **Supporting claims:**
  - Seconds, not hours.
  - Every number links to the company's annual report.
  - Free, no sign-up, no terminal needed.
- **Never claim:**
  - Bloomberg by name.
  - "Credit rating".
  - Advice.
  - Predicting defaults.
  - That it shows what interviewers will push on.

## Build order

Each step is tested, built, deployed and checked in the browser at desktop and phone width before
the next one starts.

### 1. Quick fixes

- Rename the Cloudflare project so the address becomes **zscreen-credit.pages.dev**, if that name
  is free. Keep the old address working until the new one does.
- Swap Ford off the home page's example list. It stays searchable; its debt issue is a known one.

### 2. The summary card and plain language

- **Top of every company page:**
  - One coloured verdict word, then one sentence of reasoning in a succinct, professional tone.
  - Four rows, each with a small label, a bold coloured result, and grey evidence with the
    figures in monospace:
    - **Debt**
    - **Interest cover**
    - **Liquidity**
    - **Direction**
  - One trend chart with a single marked point.
  - A **"Show the full analysis"** button that opens everything the page shows today.
- **Interest cover wording:**
  - Summary: "8.9×", with the evidence "Profit pays the interest bill 8.9 times over."
  - Ford-type cases: "Not covered".
  - One click deeper: "In 2025, operating profit of $133.1bn could pay 2025's interest bill 8.9
    times."
  - Hover or tap: "How many times a year's operating profit could pay that year's interest
    bill."
- **Explanations:** every finance term in the full analysis gets a one-line plain explanation on
  hover or tap.
- **Years:**
  - Plain years everywhere: "2025", not "FY2025".
  - Exact year-end dates stay in the financials table header and in the hover text.
- **Headings:** sentence case across the site. No spaced-out capitals.

### 3. "If operating profit falls" view

- Debt and interest cover recalculated for profit falling 10%, 20% and 30%, using only figures
  already extracted.
- No interest-rate scenario, because filings don't reliably say how much debt is floating-rate.

### 4. Altman score credibility

- Manufacturers without a market value use **Z'** instead of Z''.
- The Altman score joins the sector comparison. A company is compared only with peers scored on
  the same version.
- A grey-zone or distress-zone score adds a **"Check next"** line. It points to that company's
  free cash flow, interest cover and debt due within two years, with the figures.

### 5. Foreign companies already in the SEC data

- **What gets added:** about 1,170 companies that file a 20-F or 40-F, currently marked "not
  covered":
  - 580 use US accounting labels.
  - 591 use international (IFRS) labels. Examples: AstraZeneca, BP, Shell, GSK, Unilever,
    Diageo, Rio Tinto, SAP, Toyota, Sony, Honda, TSMC.
- **Currency:** each company is shown in the currency it reports in. No conversion.
- **Unchanged:** banks and insurers stay not rated.
- **Checks:**
  - Every extraction fix gets a FactsBuilder regression test.
  - About 10 companies are checked by hand against their filings.
  - The site's file count stays under 19,500.

### 6. Practice cases

- **The five patterns:**
  1. Buyout-loaded retailer.
  2. Cyclical manufacturer entering a downturn.
  3. Refinancing wall.
  4. Cash-burning growth company.
  5. Steady, low-debt business, where the right answer is "lend".
- **What each case contains:** 5–10 years of generated accounts, a templated business description
  and a hidden twist.
- **How it runs:**
  1. A timer starts: 45 minutes by default, adjustable.
  2. You write your lend-or-not call and tick the risks you see.
  3. The reveal shows the full analysis, the twist, and which of the key risks you spotted.
- **Settings:** UK labels and £ by default, with a switch to US labels and $.
- **Privacy:** your answers stay in your own browser.
- **No AI.**

### 7. Words

- The GitHub description.
- The top of the README: the recruiter story covering the problem, who it's for, what was built,
  and the numbers.
- One CV line.
- A Reddit post draft for candidates: a real question, no link, as the communities require.
- **Placeholder:** the README's "what I learned from users" line waits until the outreach
  conversations happen.

### 8. Screenshot

- The summary card of a well-known UK company whose verdict is mixed, not all good news. BP is
  likely; the choice is made once its data is in.
- Readable at phone size.

## Not now

- UK and EU companies not listed in the US (the ESEF filing data).
- Japan and the rest of Asia.
- Market prices.
- AI on the public site.
- A custom domain.
- A LinkedIn post.
- Converting real companies' figures into another currency.

## For the owner

- Start the outreach conversations in `docs/outreach.md`. They feed the README story.
- Post on Reddit yourself when the words are ready. I never post on your behalf.
