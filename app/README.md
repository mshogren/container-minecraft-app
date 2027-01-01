To regenerate the app's GraphQL types (`app/src/gql/**`) after changing the schema or an operation
```
npm run codegen -w app
```

CI checks that `app/src/gql/**` matches the generated output; if it fails, run the codegen command and commit the result. Do not hand-edit files under `app/src/gql/`.
