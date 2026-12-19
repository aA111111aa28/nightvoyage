import pytest

from spatial_memory.graph import DirectionalWeights, RelationGraph, edge_key


def test_edge_is_deduplicated_across_directions():
    graph = RelationGraph()
    graph.set("A", "B", "trust", 9, 1)
    graph.set("B", "A", "trust", 9, 1)
    assert len(graph) == 1
    assert edge_key("B", "A") == edge_key("A", "B")


def test_directional_weights_are_asymmetric():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=9, ba=1)
    forward = graph.get("A", "B", "trust")
    backward = graph.get("B", "A", "trust")
    assert forward.ab == pytest.approx(9)
    assert forward.ba == pytest.approx(1)
    assert backward.ab == pytest.approx(1)
    assert backward.ba == pytest.approx(9)


def test_multiple_relation_kinds_coexist_on_one_edge():
    graph = RelationGraph()
    graph.set("A", "B", "familiarity", ab=8, ba=3)
    graph.set("A", "B", "trust", ab=2, ba=9)
    assert len(graph) == 1
    assert graph.get("A", "B", "familiarity").ab == pytest.approx(8)
    assert graph.get("A", "B", "trust").ba == pytest.approx(9)


def test_strengthen_saturates_at_weight_max():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=9, ba=0)
    graph.strengthen("A", "B", "trust", delta=1.0, tick=1)  # 9 + 1*(10-9) = 10
    assert graph.get("A", "B", "trust").ab == pytest.approx(10)
    graph.strengthen("A", "B", "trust", delta=1.0, tick=2)
    assert graph.get("A", "B", "trust").ab == pytest.approx(10)


def test_strengthen_only_touches_the_named_direction():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=0, ba=0)
    graph.strengthen("A", "B", "trust", delta=0.5, tick=1)
    pair = graph.get("A", "B", "trust")
    assert pair.ab == pytest.approx(5)
    assert pair.ba == pytest.approx(0)


def test_decay_halves_weight_after_one_half_life():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=10, ba=4, tick=0)
    graph.decay_to(30)
    pair = graph.get("A", "B", "trust")
    assert pair.ab == pytest.approx(5, abs=1e-6)
    assert pair.ba == pytest.approx(2, abs=1e-6)


def test_decay_is_noop_when_tick_does_not_advance():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=10, ba=10, tick=5)
    assert graph.decay_to(5) == 0
    assert graph.get("A", "B", "trust").ab == pytest.approx(10)


def test_neighbors_filter_by_threshold_and_sort_desc():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=9, ba=1)
    graph.set("A", "C", "trust", ab=3, ba=3)
    graph.set("A", "D", "trust", ab=6, ba=6)
    strong = graph.neighbors("A", kind="trust", min_weight=5.0)
    assert [n[0] for n in strong] == ["B", "D"]
    assert strong[0][1] == pytest.approx(9)


def test_high_weight_tree_export():
    graph = RelationGraph()
    graph.set("A", "B", "trust", ab=9, ba=1)
    graph.set("B", "C", "trust", ab=4, ba=4)
    tree = graph.high_weight_tree("trust", threshold=5.0, roots=["A"])
    assert tree["A"][0]["to"] == "B"
    assert "B" not in tree or all(child["to"] != "C" for child in tree.get("B", []))
