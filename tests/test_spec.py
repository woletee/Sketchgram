"""Spec validation."""

import pytest

from sketchgram import SpecError, json_schema, load_spec, schema_path
import json


def _diagram(**overrides):
    spec = {
        "title": "Stage 1 VAE backbone",
        "style": {"palette": "pastel", "font": "virgil", "text_size": "large"},
        "groups": [
            {
                "id": "enc",
                "label": "MRI encoder",
                "color": "teal",
                "blocks": [{"id": "e1", "label": "E1", "sub": "96·128²", "shrink": 0.8}],
            },
            {
                "id": "dec",
                "label": "CT decoder",
                "color": "purple",
                "blocks": [{"id": "d1", "label": "D1", "sub": "48·256²"}],
            },
        ],
        "arrows": [{"from": "e1", "to": "dec", "label": "z"}],
        "notes": [{"kind": "loss", "label": "β·KL", "text": "keeps the latent smooth"}],
    }
    spec.update(overrides)
    return spec


def test_example_shape_loads_from_dict_and_yaml_string():
    diagram = load_spec(_diagram())
    assert diagram.title == "Stage 1 VAE backbone"
    assert diagram.groups[0].blocks[0].shrink == 0.8
    assert diagram.arrows[0].src == "e1"
    assert diagram.arrows[0].to == "dec"
    again = load_spec(
        "title: Stage 1 VAE backbone\n"
        "groups:\n"
        "  - {id: enc, label: MRI encoder, color: teal, blocks: [{id: e1, label: E1}]}\n"
    )
    assert again.groups[0].id == "enc"


def test_arrow_may_target_a_group():
    diagram = load_spec(_diagram())
    assert diagram.arrows[0].to == "dec"


def test_rejects_unknown_colour_kind_and_extra_field():
    with pytest.raises(SpecError):
        load_spec(_diagram(groups=[{"id": "g", "label": "G", "color": "navy", "blocks": []}]))
    with pytest.raises(SpecError):
        load_spec(_diagram(groups=[{"id": "g", "label": "G", "blocks": [{"id": "a", "label": "A", "kind": "cloud"}]}]))
    with pytest.raises(SpecError):
        load_spec({"title": "x", "nope": 1})


def test_rejects_duplicate_ids_and_dangling_arrows():
    with pytest.raises(SpecError, match="duplicate id"):
        load_spec(_diagram(groups=[
            {"id": "enc", "label": "A", "blocks": [{"id": "e1", "label": "E"}]},
            {"id": "e1", "label": "B", "blocks": []},
        ]))
    with pytest.raises(SpecError, match="unknown id"):
        load_spec(_diagram(arrows=[{"from": "e1", "to": "missing"}]))


def test_yaml_keeps_words_and_decimal_numbers():
    diagram = load_spec("title: no\nstyle: {seed: 010}\n")
    assert diagram.title == "no"
    assert diagram.style.seed == 10
    dated = load_spec("title: 2010-01-02\n")
    assert dated.title == "2010-01-02"
    with pytest.raises(SpecError):
        load_spec("groups:\n  - {id: g, gap: 1:30, blocks: []}\n")


def test_rejects_an_arrow_that_points_at_itself():
    with pytest.raises(SpecError, match="itself"):
        load_spec(
            _diagram(
                arrows=[{"from": "e1", "to": "e1", "label": "loop"}],
            )
        )


def test_rejects_a_grid_index_past_the_page():
    with pytest.raises(SpecError, match="less than or equal"):
        load_spec(
            _diagram(
                groups=[{"id": "g", "label": "G", "row": 100000, "blocks": []}],
                arrows=[],
                notes=[],
            )
        )


def test_rejects_non_positive_shrink_and_missing_file():
    with pytest.raises(SpecError):
        load_spec(_diagram(groups=[{"id": "g", "label": "G", "blocks": [{"id": "a", "label": "A", "shrink": 0}]}]))
    with pytest.raises(SpecError, match="not found"):
        load_spec("no-such-diagram.yaml")


def test_schema_covers_the_document_and_matches_the_exported_file():
    schema = json_schema()
    assert schema["properties"].keys() >= {"title", "style", "groups", "arrows", "notes"}
    on_disk = json.loads(schema_path().read_text(encoding="utf-8"))
    assert on_disk == schema
