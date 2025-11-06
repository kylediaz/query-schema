from typing import Literal

from chromadb.utils import embedding_functions


def get_embedding_function(
    environment: Literal["development", "testing", "production"],
    openai_api_key: str,
) -> embedding_functions.EmbeddingFunction:
    return embedding_functions.OpenAIEmbeddingFunction(
        api_key=openai_api_key,
        model_name="text-embedding-ada-002",
    )

