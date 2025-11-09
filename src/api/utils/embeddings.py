from typing import Any, Literal

from chromadb.api.types import Documents, Embeddings
from chromadb.utils import embedding_functions
from chromadb.utils.embedding_functions import (
    HuggingFaceSparseEmbeddingFunction,
)

from api.config import Settings


class MockEmbeddingFunction(embedding_functions.EmbeddingFunction):
    def __init__(self) -> None:
        return

    def __call__(self, input: Documents) -> Embeddings:
        return [0.0]

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "MockEmbeddingFunction":
        MockEmbeddingFunction.validate_config(config)
        return MockEmbeddingFunction()

    @staticmethod
    def name() -> str:
        return "mock"

    def get_config(self) -> dict[str, Any]:
        return {}

    def max_tokens(self) -> int:
        return 256

    @staticmethod
    def validate_config(config: dict[str, Any]) -> None:
        return


def get_embedding_function(
    environment: Literal["development", "testing", "production"],
    openai_api_key: str,
) -> embedding_functions.EmbeddingFunction:
    if environment == "testing":
        return MockEmbeddingFunction()
    return embedding_functions.OpenAIEmbeddingFunction(
        api_key=openai_api_key,
        model_name="text-embedding-ada-002",
    )

def get_dense_embedding_function(
    settings: Settings,
) -> embedding_functions.EmbeddingFunction:
    if settings.environment == "testing":
        return MockEmbeddingFunction()
    return HuggingFaceSparseEmbeddingFunction(
        model_name="prithivida/Splade_PP_en_v1",
        device="cpu"
    )
