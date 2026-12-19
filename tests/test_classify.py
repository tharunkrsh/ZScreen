from zscreen.classify import classify


def test_operating_company_has_three_peer_tiers_narrow_to_broad():
    c = classify(2834, sic_description="Pharmaceutical Preparations")
    assert c.rated and not c.reit and c.manufacturer
    assert [(g.level, g.code) for g in c.peer_groups] == [
        ("industry", "sic4:2834"), ("major group", "sic2:28"), ("division", "div:20")]
    assert c.peer_groups[0].label == "Pharmaceutical Preparations"
    assert c.peer_groups[1].label == "Chemicals and pharmaceuticals"
    assert c.peer_groups[2].label == "Manufacturing"


def test_banks_and_insurers_are_not_rated_or_compared():
    for sic in (6021, 6331, 6770):
        c = classify(sic)
        assert c.financial and not c.rated and c.peer_groups == ()


def test_reits_are_rated_and_only_meet_other_reits():
    c = classify(6798, sic_description="Real Estate Investment Trusts")
    assert c.reit and c.rated
    assert [g.code for g in c.peer_groups] == ["sic4:6798"]


def test_no_sic_falls_back_to_sector_name_and_has_no_peers():
    assert classify(None, sector="Financials").financial
    assert classify(None, sector="Real Estate").reit
    assert classify(None, sector="Industrials").peer_groups == ()


def test_non_manufacturers_and_services():
    c = classify(7372, sic_description="Services-Prepackaged Software")
    assert not c.manufacturer and c.peer_groups[2].label == "Services"
