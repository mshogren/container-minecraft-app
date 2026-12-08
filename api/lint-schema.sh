#! /bin/sh

.venv/bin/strawberry export-schema cma.schema | npx graphql-schema-linter -s -e relay-page-info-spec