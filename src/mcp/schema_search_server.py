import json
import logging

from dotenv import load_dotenv

from api.config import get_settings
from api.services.chromadb import ChromaService
from mcp.server import FastMCP

# Load environment variables from .env file into os.environ
load_dotenv()

# Configure logging to stderr (MCP requirement for STDIO transport)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],  # This writes to stderr by default
)
logger = logging.getLogger(__name__)

# Initialize FastMCP server
mcp = FastMCP(
    "schema-search",
    instructions="Use this search tool to learn information about the user's database schemas.",
)


@mcp.tool()
def search_database_schemas(query: str) -> str:
    """Search database schemas using semantic search.

    Args:
        query: Natural language search query (e.g., "user authentication tables")

    Returns:
        JSON string containing array of matching table results with:
        - source_id: ID of the source database
        - source_name: Name of the source database
        - schema_name: Database schema name
        - table_name: Table name
        - description: Detailed description of the table
        - columns: Array of column information (name, type, nullable, is_primary_key)
        - score: Relevance score (0-1, higher is better)
    """
    try:
        settings = get_settings()
        chroma_service = ChromaService(settings)

        results = chroma_service.search(query, n_results=10)

        results_dict = [result.model_dump() for result in results]

        return json.dumps(results_dict, indent=2)

    except Exception as e:
        logger.error(f"Error performing search: {e}", exc_info=True)
        error_response = {"error": str(e), "message": "Failed to perform search"}
        return json.dumps(error_response, indent=2)


def main():
    logger.info("Starting schema search MCP server...")
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
