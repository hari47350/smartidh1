import pytest
from unittest.mock import MagicMock, patch

from storage.chroma_indexer import ChromaIndexer


# ---------------------------------------------------------
# FIXTURE: Create a mocked Chroma client
# ---------------------------------------------------------
@pytest.fixture
def mocked_indexer():

    # Patch ChromaClient inside chroma_indexer module
    with patch("storage.chroma_indexer.ChromaClient") as MockClient:

        mock_client_instance = MockClient.return_value
        mock_collection = MagicMock()
        mock_client_instance.get_or_create_collection.return_value = mock_collection

        indexer = ChromaIndexer()

        return indexer, mock_client_instance, mock_collection


# ---------------------------------------------------------
# TEST 1 — Batch Upsert Works + Calls Correct Chroma APIs
# ---------------------------------------------------------
def test_batch_upsert(mocked_indexer):
    indexer, mock_client, mock_collection = mocked_indexer

    tenant = "t1"
    docs = ["hello", "world"]
    ids = ["d1", "d2"]
    embeddings = [[0.1]*5, [0.2]*5]

    indexer.batch_upsert(
        tenant=tenant,
        ids=ids,
        documents=docs,
        embeddings=embeddings
    )

    mock_client.get_or_create_collection.assert_called_once_with("tenant_t1")
    mock_collection.upsert.assert_called_once()


# ---------------------------------------------------------
# TEST 2 — Retry Logic Re-attempts on Failure
# ---------------------------------------------------------
def test_retry_logic(mocked_indexer):
    indexer, mock_client, mock_collection = mocked_indexer

    # Fail first call, succeed second time
    mock_collection.upsert.side_effect = [
        Exception("Temporary failure"),
        None
    ]

    indexer.batch_upsert(
        tenant="t2",
        ids=["A"],
        documents=["doc"],
        embeddings=[[0.5]*5],
        retries=2
    )

    assert mock_collection.upsert.call_count == 2


# ---------------------------------------------------------
# TEST 3 — Namespace Isolation
# ---------------------------------------------------------
def test_namespace_isolation(mocked_indexer):
    indexer, mock_client, mock_collection = mocked_indexer

    indexer.batch_upsert(
        tenant="tenant_A",
        ids=["1"],
        documents=["doc1"],
        embeddings=[[0.11]*5]
    )
    indexer.batch_upsert(
        tenant="tenant_B",
        ids=["2"],
        documents=["doc2"],
        embeddings=[[0.22]*5]
    )

    # Two different namespaces should be created
    expected_calls = [
        ("tenant_tenant_A",),
        ("tenant_tenant_B",)
    ]

    actual_calls = [
        call.args for call in mock_client.get_or_create_collection.call_args_list
    ]

    assert actual_calls == expected_calls


# ---------------------------------------------------------
# TEST 4 — No Partial Failures: If one fails, entire batch retries
# ---------------------------------------------------------
def test_no_partial_failures(mocked_indexer):
    indexer, mock_client, mock_collection = mocked_indexer

    # Force failure always
    mock_collection.upsert.side_effect = Exception("Fail all the time")

    with pytest.raises(Exception):
        indexer.batch_upsert(
            tenant="t_fail",
            ids=["x1", "x2"],
            documents=["d1", "d2"],
            embeddings=[[1]*5, [2]*5],
            retries=1
        )

    # Should try exactly 1 + 1 retries = 2 attempts
    assert mock_collection.upsert.call_count == 2
