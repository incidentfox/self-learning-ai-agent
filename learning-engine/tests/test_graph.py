from core.entities import Entity, EntityType
from core.graph import KnowledgeGraph


def test_remove_entity_clears_alias_index_for_substring_fallback():
    graph = KnowledgeGraph()
    a = Entity(entity_id="a", entity_type=EntityType.TOOL, name="alpha", aliases=["gw"])
    b = Entity(entity_id="b", entity_type=EntityType.TOOL, name="gw-service")
    graph.add_entity(a)
    graph.add_entity(b)

    assert graph.remove_entity("a") is True
    found = graph.find_entity("gw")
    assert found is not None
    assert found.entity_id == "b"


def test_remove_entity_preserves_other_entity_sharing_alias():
    graph = KnowledgeGraph()
    a = Entity(entity_id="a", entity_type=EntityType.TOOL, name="alpha", aliases=["payments"])
    b = Entity(entity_id="b", entity_type=EntityType.TOOL, name="beta", aliases=["payments"])
    graph.add_entity(a)
    graph.add_entity(b)

    assert graph.remove_entity("a") is True
    found = graph.find_entity("payments")
    assert found is not None
    assert found.entity_id == "b"


def test_remove_entity_prunes_empty_name_entries_for_substring_search():
    graph = KnowledgeGraph()
    a = Entity(entity_id="a", entity_type=EntityType.TOOL, name="alpha", aliases=["primary"])
    graph.add_entity(a)

    assert graph.remove_entity("a") is True
    assert graph.find_entity("alp") is None
    assert graph.find_entity("prim") is None
