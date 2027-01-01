This project uses [uv](https://docs.astral.sh/uv/) to manage Python versions and package dependencies

To install dependencies
```
uv sync
```

To run the api for development
```
uvicorn main:app --reload --log-config logging.yaml
```

To regenerate the checked-in GraphQL schema (`api/schema.graphql`) after changing the api
```
./export-schema.sh
```

CI checks that `api/schema.graphql` matches the schema exported from `cma.schema`; commit the regenerated file with the api change.
