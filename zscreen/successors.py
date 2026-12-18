"""Companies that reorganised under a new SEC filer (CIK) that hasn't filed a 10-K yet.

After a holding-company reorganisation the ticker moves to the new filer, which files an 8-K12B
("successor issuer") but has no annual report until its first year end. The 10-Ks stay under the
old filer, and SEC's data has no field linking the two, so the links are listed here by hand.
ZScreen reads the predecessor's 10-Ks until the successor files its own, and says so on the page.

Add an entry only after checking on sec.gov that the new filer filed an 8-K12B naming the old one.
Remove it once the successor has filed its first 10-K (ZScreen then uses that automatically).
"""

# successor CIK -> (predecessor CIK, predecessor name)
PREDECESSORS: dict[int, tuple[int, str]] = {
    2115436: (34088, "Exxon Mobil Corp"),  # ExxonMobil Holdings Corp (XOM); 8-K12B filed 2026
}
