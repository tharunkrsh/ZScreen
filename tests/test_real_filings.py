"""Regressions from checking real 10-Ks (docs/verification.md). Each test copies one company's
tagging pattern with FactsBuilder; the numbers are from the filing, in millions."""

from datetime import date

from conftest import FactsBuilder
from zscreen.extract import extract, extract_history

END, FILED, START = "2025-12-31", "2026-02-10", "2025-01-01"
AS_OF = date(2026, 6, 1)


def _b(**instant):
    b = FactsBuilder()
    b.add("Assets", 100_000, END, filed=FILED, accn="A")
    for tag, val in instant.items():
        b.add(tag, val, END, filed=FILED, accn="A")
    return b


def _dur(b, **dur):
    for tag, val in dur.items():
        b.add(tag, val, END, start=START, filed=FILED, accn="A")
    return b


def test_cat_current_portion_from_maturity_table():
    # Caterpillar: LongTermDebtNoncurrent + ShortTermBorrowings on the balance sheet; the current
    # portion of long-term debt is tagged only in the maturity table.
    b = _b(LongTermDebtNoncurrent=30_696, ShortTermBorrowings=5_514,
           LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths=7_120)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 43_330
    assert ex.values["debt_current"] == 12_634
    assert "maturity table" in ex.sources["total_debt"]


def test_maturity_table_not_used_when_current_portion_is_tagged():
    b = _b(LongTermDebtNoncurrent=1_000, LongTermDebtCurrent=50,
           LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths=60)
    assert extract(b.doc, AS_OF).values["total_debt"] == 1_050


def test_gm_all_in_total_debt_tag():
    # GM: no debt parts tagged without segment labels, only the combined total.
    b = _b(LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities=131_574)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 131_574
    assert ex.sources["total_debt"] == "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"


def test_ford_segment_only_debt_is_missing_not_zero():
    # Ford: debt is tagged only per segment (Company excluding Ford Credit / Ford Credit), which
    # SEC's company facts don't carry, so there is no total to read.
    ex = extract(_b().doc, AS_OF)
    assert "total_debt" not in ex.values
    note = next(n for n in ex.notes if "total debt" in n)
    assert "segment" in note and "may have no borrowings" not in note


def test_boeing_interest_and_debt_expense():
    b = _dur(_b(), InterestAndDebtExpense=2_771, InterestPaidNet=2_630)
    ex = extract(b.doc, AS_OF)
    assert ex.values["interest_expense"] == 2_771 and ex.sources["interest_expense"] == "InterestAndDebtExpense"


def test_cash_interest_paid_when_no_expense_tagged():
    # Caterpillar / GM: no group interest expense tag; cash interest paid stands in and is labelled.
    b = _dur(_b(), InterestPaidNet=1_842)
    ex = extract(b.doc, AS_OF)
    assert ex.values["interest_expense"] == 1_842
    assert "cash interest paid" in ex.sources["interest_expense"]
    assert any("cash interest paid" in n for n in ex.notes)


def test_successor_holding_company_reads_predecessor_10ks(monkeypatch):
    # ExxonMobil Holdings (new CIK, no 10-K yet) -> Exxon Mobil Corp's 10-Ks, with a note.
    from conftest import FakeClient, acme
    from zscreen import pipeline

    monkeypatch.setattr(pipeline, "PREDECESSORS", {999: (1234, "Acme Old Corp")})
    empty = FactsBuilder().doc
    client = FakeClient({999: empty, 1234: acme()}, {999: 3711, 1234: 3711})
    p = pipeline.build_profile(client, "ACME", 999, lambda t, d: 16.0, as_of=date(2024, 6, 1))
    assert p["years"] and p["status"] == "scored"
    assert "Acme Old Corp" in p["warnings"][0] and "CIK 1234" in p["warnings"][0]
    # Filing links point at the filer that holds the 10-K, not the new holding company.
    monkeypatch.setattr(pipeline, "filing_url", lambda cik, acc: f"/{cik}/")
    p = pipeline.build_profile(client, "ACME", 999, lambda t, d: 16.0, as_of=date(2024, 6, 1))
    assert p["years"][-1]["filing_url"] == "/1234/"


def test_mcd_short_term_items_classified_long_term_not_double_counted():
    # McDonald's: LongTermDebt == LongTermDebtNoncurrent, so current maturities and commercial
    # paper are already inside the non-current figure.
    b = _b(LongTermDebt=39_973, LongTermDebtNoncurrent=39_973, LongTermDebtCurrent=725, CommercialPaper=798)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 39_973
    assert "classified as long-term" in ex.sources["total_debt"]


def test_googl_current_portion_still_added_when_totals_differ():
    b = _b(LongTermDebt=49_085, LongTermDebtNoncurrent=46_547, LongTermDebtCurrent=1_996, CommercialPaper=0)
    assert extract(b.doc, AS_OF).values["total_debt"] == 48_543


def test_reit_debt_from_separate_instruments():
    # Realty Income: notes payable, secured debt and commercial paper, no long-term debt total.
    b = _b(NotesPayable=25_032, SecuredDebt=38, CommercialPaper=517)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 25_587
    assert any("may be understated" in n for n in ex.notes)


def test_only_short_term_debt_is_flagged():
    ex = extract(_b(CommercialPaper=500).doc, AS_OF)
    assert ex.values["total_debt"] == 500
    assert any("only short-term debt" in n for n in ex.notes)


def test_ebit_from_pretax_adds_back_cash_interest_when_no_expense_tagged():
    b = _dur(_b(), IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest=900,
             InterestPaidNet=100)
    ex = extract(b.doc, AS_OF)
    assert ex.values["ebit"] == 1_000 and "cash interest paid" in ex.sources["ebit"]
    assert not any("no interest expense found" in n for n in ex.notes)


def test_chevron_refinanced_short_term_debt_not_double_counted():
    # DebtCurrent is tagged before $9,941m is reclassified into long-term debt.
    b = _b(DebtCurrent=10_918, ShortTermDebtRefinancedAmount=9_941, LongTermDebtAndCapitalLeaseObligations=39_781)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 40_758 and ex.values["debt_current"] == 977


def test_deere_partial_debt_dropped_when_interest_implies_it_is_incomplete():
    # Only DebtCurrent and SecuredDebt are tagged; long-term borrowings use a company tag.
    b = _dur(_b(DebtCurrent=15_102, SecuredDebt=5_503), InterestExpense=2_849)
    ex = extract(b.doc, AS_OF)
    assert "total_debt" not in ex.values
    assert any("look incomplete" in n and "14%" in n for n in ex.notes)


def test_partial_debt_kept_when_interest_rate_is_plausible():
    b = _dur(_b(NotesPayable=25_032, SecuredDebt=38, CommercialPaper=517), InterestPaidNet=1_072)
    assert extract(b.doc, AS_OF).values["total_debt"] == 25_587


def test_utility_total_operating_revenue():
    # Duke: the statement total is tagged RegulatedAndUnregulatedOperatingRevenue; contract revenue is smaller.
    b = _dur(_b(), RegulatedAndUnregulatedOperatingRevenue=32_237, RevenueFromContractWithCustomerIncludingAssessedTax=31_741)
    assert extract(b.doc, AS_OF).values["sales"] == 32_237


def test_ibm_one_line_tagged_twice_counted_once():
    b = _b(LongTermDebtNoncurrent=54_836, LongTermDebtAndCapitalLeaseObligationsCurrent=6_424, ShortTermBorrowings=6_424)
    assert extract(b.doc, AS_OF).values["total_debt"] == 61_260


def test_tesla_long_term_debt_tag_without_current_part():
    b = _b(LongTermDebt=6_584, DebtCurrent=1_569, DebtInstrumentCarryingAmount=8_177)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 8_153 and "excludes it" in ex.sources["total_debt"]


def test_long_term_debt_with_current_part_left_alone():
    b = _b(LongTermDebt=8_100, DebtCurrent=1_500, DebtInstrumentCarryingAmount=8_177)
    assert extract(b.doc, AS_OF).values["total_debt"] == 8_100


def test_disney_negative_interest_expense_taken_as_a_cost():
    b = _dur(_b(), InterestExpense=-1_906)
    assert extract(b.doc, AS_OF).values["interest_expense"] == 1_906


def test_debt_maturity_table_read_from_the_debt_note():
    # Principal due by year from the debt note; a company off the calendar uses the rolling tags.
    mat = "LongTermDebtMaturitiesRepaymentsOfPrincipal"
    ex = extract(_b(**{f"{mat}InNextTwelveMonths": 1_500, f"{mat}InYearTwo": 2_000,
                       f"{mat}InYearThree": 2_500, f"{mat}InRollingYearFour": 1_000,
                       f"{mat}AfterYearFive": 9_000}).doc, AS_OF)
    assert ex.maturities == {"y1": 1_500, "y2": 2_000, "y3": 2_500, "y4": 1_000, "later": 9_000}


def test_microsoft_depreciation_and_amortization_tagged_separately():
    ex = extract(_dur(_b(), Depreciation=34_300, AmortizationOfIntangibleAssets=4_700).doc, AS_OF)
    assert ex.values["d_and_a"] == 39_000
    assert ex.sources["d_and_a"] == "Depreciation + AmortizationOfIntangibleAssets"
    assert any("added together" in n for n in ex.notes)


def test_a_tagged_total_is_used_over_the_parts():
    ex = extract(_dur(_b(), DepreciationDepletionAndAmortization=500, Depreciation=300, AmortizationOfIntangibleAssets=150).doc, AS_OF)
    assert ex.values["d_and_a"] == 500


def test_alphabet_depreciation_alone_when_there_is_little_to_amortize():
    ex = extract(_dur(_b(FiniteLivedIntangibleAssetsNet=180), Depreciation=21_136).doc, AS_OF)
    assert ex.values["d_and_a"] == 21_136
    assert any("depreciation only" in n for n in ex.notes)


def test_itw_depreciation_alone_refused_when_amortization_is_missing():
    ex = extract(_dur(_b(FiniteLivedIntangibleAssetsNet=4_000), Depreciation=300).doc, AS_OF)
    assert "d_and_a" not in ex.values


def _labels(ends_and_labels):
    b = FactsBuilder()
    for i, (end, fy) in enumerate(ends_and_labels):
        filed = f"{int(end[:4]) + 1}-03-01"
        b.add("Assets", 100, end, filed=filed, accn=f"A{i}")
        b.add("Revenues", 100, end, start=f"{int(end[:4]) - 1}{end[4:]}", filed=filed, accn=f"A{i}")
        for f in b.doc["facts"]["us-gaap"]["Assets"]["units"]["USD"]:
            if f["accn"] == f"A{i}":
                f["fy"] = fy
    return [ex.fiscal_year for ex in extract_history(b.doc, date(2026, 6, 1))]


def test_gatx_year_label_one_out_is_corrected():
    # The SEC labels GATX's December 2022 accounts 2021, so the page showed 2021 twice.
    assert _labels([("2021-12-31", 2021), ("2022-12-31", 2021), ("2023-12-31", 2023), ("2024-12-31", 2024)]) == [
        2021, 2022, 2023, 2024]


def test_year_labels_that_follow_the_companys_own_pattern_are_kept():
    # A retailer whose 2024 year ends in early 2025, and a 52-week year ending around 31 December.
    assert _labels([("2023-01-28", 2022), ("2024-02-03", 2023), ("2025-02-01", 2024)]) == [2022, 2023, 2024]
    assert _labels([("2022-01-01", 2021), ("2022-12-31", 2022), ("2023-12-30", 2023)]) == [2021, 2022, 2023]
