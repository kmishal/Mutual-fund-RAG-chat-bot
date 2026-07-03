from __future__ import annotations

from backend.rag.fund_resolver import resolve_fund
from backend.storage.metadata_store import MetadataStore


def load_funds(root_dir):
    with MetadataStore(str(root_dir / "data" / "metadata.sqlite")) as store:
        return store.list_funds()


def test_resolver_maps_common_alias_to_fund(root_dir):
    result = resolve_fund(
        "What is the expense ratio of DSP Multicap?",
        load_funds(root_dir),
    )

    assert result["status"] == "resolved"
    assert result["fundId"] == "dsp-multicap-fund"
    assert result["reason"] == "exact_or_alias"


def test_resolver_uses_selected_fund_id_when_provided(root_dir):
    result = resolve_fund(
        "What is the NAV?",
        load_funds(root_dir),
        selected_fund_id="dsp-multicap-fund",
    )

    assert result["status"] == "resolved"
    assert result["fundId"] == "dsp-multicap-fund"
    assert result["reason"] == "selectedFundId"


def test_resolver_asks_for_clarification_on_ambiguous_partial(root_dir):
    result = resolve_fund(
        "What is the risk level of the small cap fund?",
        load_funds(root_dir),
    )

    assert result["status"] == "clarification"
    option_ids = {option["id"] for option in result["options"]}
    assert option_ids == {
        "edelweiss-small-cap-fund",
        "mahindra-manulife-small-cap-fund",
    }


def test_resolver_rejects_unsupported_fund(root_dir):
    result = resolve_fund(
        "What is the expense ratio of Axis Bluechip Fund?",
        load_funds(root_dir),
    )

    assert result["status"] == "unsupported"
    assert result["reason"] == "no_tracked_fund_match"


def test_resolver_rejects_unknown_selected_fund(root_dir):
    result = resolve_fund(
        "What is the NAV?",
        load_funds(root_dir),
        selected_fund_id="axis-bluechip-fund",
    )

    assert result["status"] == "unsupported"
    assert result["reason"] == "selected_fund_not_tracked"

