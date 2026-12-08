#! /bin/sh

.venv/bin/strawberry export-schema mcm.schema | npx graphql-schema-linter -s -e relay-page-info-spec