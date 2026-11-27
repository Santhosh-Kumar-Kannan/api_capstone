"""GraphQL schema (Strawberry), mounted at /graphql."""

import strawberry
from strawberry.fastapi import GraphQLRouter


@strawberry.type
class Query:
    @strawberry.field
    def health(self) -> str:
        return "ok"


schema = strawberry.Schema(query=Query)
graphql_router = GraphQLRouter(schema)
