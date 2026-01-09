import json
import logging

from dotenv import load_dotenv

from api.config import get_settings
from api.services.chromadb import ChromaService
from mcp.server import FastMCP

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)


mcp = FastMCP(
    "schema-search",
    instructions="Use this search tool to learn information about the user's database schemas and API endpoints.",
)


@mcp.tool()
def search_schemas(query: str, doc_type: str | None = None) -> str:
    """Search database schemas and API endpoints using semantic search.

    Args:
        query: Natural language search query (e.g., "user authentication tables" or "payment endpoints")
        doc_type: Optional filter by document type ("table" or "endpoint")

    Returns:
        JSON string containing array of matching results. For tables:
        - source_id, source_name, schema_name, table_name, description, columns
        For endpoints:
        - source_id, source_name, path, method, summary, description, parameters
    """
    try:
        settings = get_settings()
        chroma_service = ChromaService(settings)

        results = chroma_service.search(query, doc_type=doc_type, n_results=10)

        results_list = []
        for result in results:
            result_dict = {
                "id": result.id,
                "document": result.document,
                "score": result.score,
                **result.metadata,
            }
            results_list.append(result_dict)

        return json.dumps(results_list, indent=2)

    except Exception as e:
        logger.error(f"Error performing search: {e}", exc_info=True)
        error_response = {"error": str(e), "message": "Failed to perform search"}
        return json.dumps(error_response, indent=2)


def main():
    logger.info("Starting schema search MCP server...")
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
