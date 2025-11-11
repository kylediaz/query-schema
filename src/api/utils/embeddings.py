from typing import Any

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


def get_dense_embedding_function(
    settings: Settings,
    model_name: str = "text-embedding-3-small",
) -> embedding_functions.EmbeddingFunction:
    if settings.environment == "testing":
        return MockEmbeddingFunction()
    if model_name == "text-embedding-3-small":
        return embedding_functions.OpenAIEmbeddingFunction(
            api_key=settings.openai_api_key,
            model_name="text-embedding-3-small",
        )
    elif model_name == "text-embedding-3-large":
        return embedding_functions.OpenAIEmbeddingFunction(
            api_key=settings.openai_api_key,
            model_name="text-embedding-3-large",
        )
    else:
        raise ValueError(
            f"Unsupported dense embedding model: {model_name}. "
            f"Supported models: text-embedding-3-small, text-embedding-3-large"
        )

def get_sparse_embedding_function(
    settings: Settings,
    model_name: str = "prithivida/Splade_PP_en_v1",
) -> embedding_functions.EmbeddingFunction:
    if settings.environment == "testing":
        return MockEmbeddingFunction()

    # For now, we only support this specific model
    if model_name == "prithivida/Splade_PP_en_v1":
        return HuggingFaceSparseEmbeddingFunction(
            model_name=model_name,
            device="cpu",
        )
    else:
        raise ValueError(
            f"Unsupported sparse embedding model: {model_name}. "
            f"Supported models: prithivida/Splade_PP_en_v1"
        )
