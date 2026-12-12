import { defineConfig } from 'eslint/config';
import globals from 'globals';
import tsParser from '@typescript-eslint/parser';
import prettier from 'eslint-plugin-prettier/recommended';
import { createTypeScriptImportResolver } from 'eslint-import-resolver-typescript';
import typescriptEslint from 'typescript-eslint';
import importPlugin from 'eslint-plugin-import-x';
import eslintReact from '@eslint-react/eslint-plugin';
import reactHooksPlugin from 'eslint-plugin-react-hooks';
import eslintPluginJsxA11y from 'eslint-plugin-jsx-a11y-x';
import js from '@eslint/js';

export default defineConfig([
  js.configs.recommended,
  typescriptEslint.configs.recommended,
  prettier,
  eslintReact.configs['disable-conflict-eslint-plugin-react-hooks'],
  eslintReact.configs['recommended-typescript'],
  reactHooksPlugin.configs.flat.recommended,
  eslintPluginJsxA11y.configs.recommended,
  importPlugin.flatConfigs.recommended,
  importPlugin.flatConfigs.typescript,
  {
    languageOptions: {
      globals: {
        ...globals.browser,
      },

      parser: tsParser,
      ecmaVersion: 13,
      sourceType: 'module',

      parserOptions: {
        ecmaFeatures: {
          jsx: true,
        },
      },
    },

    rules: {
      'no-shadow': 'off',
      '@typescript-eslint/no-shadow': 'error',
      'no-unused-vars': 'off',
      '@typescript-eslint/no-unused-vars': 'error',
      'react/react-in-jsx-scope': 'off',

      'import-x/extensions': [
        'error',
        'ignorePackages',
        {
          ts: 'never',
          tsx: 'never',
        },
      ],

      'import-x/no-extraneous-dependencies': [
        'error',
        {
          devDependencies: ['!**/*.test.js'],
        },
      ],
    },

    settings: {
      'import-x/resolver-next': [
        createTypeScriptImportResolver({
          alwaysTryTypes: true,
        }),
      ],
      react: {
        version: 'detect',
      },
    },
  },
  {
    // The build scripts run in node, not the browser: same rules, different globals.
    files: ['scripts/**/*.{mjs,js,ts}'],
    languageOptions: {
      globals: {
        ...globals.node,
      },
    },
    rules: {
      // Node runs these files directly with type stripping, which needs the real
      // extension in the import; the default rule expects it to be omitted.
      'import-x/extensions': ['error', 'ignorePackages', { ts: 'always' }],
    },
  },
]);
