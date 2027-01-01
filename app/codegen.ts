import type { CodegenConfig } from '@graphql-codegen/cli';

const config: CodegenConfig = {
  schema: '../api/schema.graphql',
  documents: ['src/**/*.{ts,tsx}', '!src/gql/**'],
  generates: {
    './src/gql/': {
      preset: 'client',
      presetConfig: { gqlTagName: 'gql' },
      config: {
        scalars: { DateTime: 'string' },
        strictScalars: true,
        enumType: 'const',
        useTypeImports: true,
      },
    },
  },
};

export default config;
