#! /bin/sh
# Regenerate the checked-in GraphQL schema (api/schema.graphql).
#
# The schema is exported from the same `cma.schema` target the api serves and
# the schema linter uses. It is written to a temporary file and moved into
# place only after strawberry succeeds, so a failed export never truncates the
# committed file.
#
# A strawberry-graphql upgrade can change description wrapping or field order,
# so CI's drift check will fail on such a bump until this script is run and the
# regenerated schema is committed. That is the check doing its job.
set -eu

cd "$(dirname "$0")"
tmp="schema.graphql.tmp.$$"
trap 'rm -f "$tmp"' EXIT

.venv/bin/strawberry export-schema cma.schema > "$tmp"
mv "$tmp" schema.graphql
