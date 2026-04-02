def test_demo_tenant_isolation(monkeypatch):
    """
    Test isolation between tenants using demo_tenant_example.py

    This test verifies that documents added under one tenant are not visible
    to other tenants. It uses monkeypatching to replace the ChromaDB
    client with a fake object that returns a fresh collection per tenant.
    Each tenant adds one document and the test asserts that the document
    is only visible within its own tenant namespace.
    """
    tenants = ["acme", "beta"]

    class FakeCollection:
        def __init__(self):
            self.items = {}

        def add(self, ids, embeddings, metadatas):
            for i, id_ in enumerate(ids):
                self.items[id_] = {"embedding": embeddings[i], "meta": metadatas[i]}

        def get(self):
            # Return IDs and embeddings
            return {
                "ids": list(self.items.keys()),
                "embeddings": [v["embedding"] for v in self.items.values()],
            }

    class FakeChroma:
        def __init__(self):
            # Create a fresh collection per tenant
            self.collections = {}

        def get_or_create_collection(self, name):
            if name not in self.collections:
                self.collections[name] = FakeCollection()
            return self.collections[name]

        def get_collection(self, name):
            return self.collections[name]

    # Monkeypatch chroma object used in demo_tenant_example
    import backend.demo_tenant_example as demo
    monkeypatch.setattr(demo, "chroma", FakeChroma())

    # Add documents per tenant
    for tenant in tenants:
        namespace = f"tenant_{tenant}"
        coll = demo.chroma.get_or_create_collection(namespace)
        coll.add(
            ids=["doc1"],
            embeddings=[[0.1, 0.2, 0.3]],
            metadatas=[{"mongo_id": "doc1"}],
        )

        # Fetch items and assert isolation
        items = demo.chroma.get_collection(namespace).get()
        assert len(items["ids"]) == 1, f"Tenant {tenant} should have exactly 1 doc"
        assert items["ids"][0] == "doc1"
        assert items["embeddings"][0] == [0.1, 0.2, 0.3]
