from oakley_tracker.authenticity import score_listing, verdict
from oakley_tracker.config import Config
from oakley_tracker.models import Listing


def cfg():
    return Config()


def test_genuine_used_pair_scores_well():
    l = Listing(
        source="ebay",
        title="Authentic Oakley Minute 2.0 sunglasses with box O-Matter 03-963",
        url="http://x/1",
        price=95.0,
        condition="used",
        seller_feedback=99.5,
    )
    score_listing(l, cfg())
    assert l.authenticity_score >= 70
    assert verdict(l.authenticity_score) == "likely genuine"


def test_cheap_new_is_flagged_fake():
    l = Listing(
        source="ebay",
        title="Oakley Minute sunglasses BRAND NEW",
        url="http://x/2",
        price=12.0,
        condition="new",
    )
    score_listing(l, cfg())
    assert l.authenticity_score < 50
    assert any("below the counterfeit floor" in f for f in l.authenticity_flags)


def test_replica_wording_tanks_score():
    l = Listing(
        source="depop",
        title="Oakley Minute style replica sunglasses inspired by",
        url="http://x/3",
        price=30.0,
    )
    score_listing(l, cfg())
    assert l.authenticity_score < 40


def test_aftermarket_lenses_not_the_item():
    l = Listing(
        source="ebay",
        title="Replacement lenses for Oakley Minute — aftermarket, fits Oakley",
        url="http://x/4",
        price=15.0,
    )
    score_listing(l, cfg())
    assert l.authenticity_score < 40
    assert any("suspicious wording" in f for f in l.authenticity_flags)


def test_wrong_product_minute_machine_excluded():
    l = Listing(
        source="ebay",
        title="Oakley Minute Machine watch titanium",
        url="http://x/5",
        price=400.0,
    )
    score_listing(l, cfg())
    assert any("wrong item" in f for f in l.authenticity_flags)


def test_missing_brand_and_model_penalized():
    l = Listing(source="ebay", title="Cool sport sunglasses", url="http://x/6", price=50.0)
    score_listing(l, cfg())
    assert l.authenticity_score < 40
