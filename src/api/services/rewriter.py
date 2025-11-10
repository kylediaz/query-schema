import openai
from pydantic import BaseModel, conlist

from api.config import Settings


class Description(BaseModel):
    analysis: str
    description: str


class RewrittenQuery(BaseModel):
    analysis: str
    rewritten_queries: conlist(str, min_length=1, max_length=5)


class Rewriter:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = openai.OpenAI(api_key=settings.openai_api_key)

    def describe_schema(self, schema: str) -> str:
        response = self.client.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that describes the schema of a database. Given a database schema, describe it in a way that is easy to understand."},
                {"role": "user", "content": schema},
            ],
            response_format=Description,
        )
        return response.choices[0].message.parsed.description

    def rewrite_query(self, query: str) -> list[str]:
        response = self.client.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that does query expanstion. Given a user's query, rewrite it to generate 5-10 different queries that are likely to be relevant to the user's query."},
                {"role": "user", "content": query},
            ],
            response_format=RewrittenQuery,
        )
        return response.choices[0].message.parsed.rewritten_queries

if __name__ == "__main__":
    settings = Settings()
    query_rewriter = Rewriter(settings)
    print(query_rewriter.rewrite_query("What are the most popular products sold by the company?"))
