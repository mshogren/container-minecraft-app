/// <reference types="vitest" />
import { defineConfig, UserConfig } from 'vite';
import react from '@vitejs/plugin-react';
import checker from 'vite-plugin-checker';
import purgeCSSPlugin from '@fullhuman/postcss-purgecss';
import { viteSingleFile } from 'vite-plugin-singlefile';

const purge = purgeCSSPlugin({
  content: ['./index.html', './src/**/*.tsx'],
});

export default defineConfig(({ mode }) => {
  return {
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/setup.ts'],
      coverage: {
        provider: 'v8',
        // The include list is the denominator: without it, files no test
        // imports are simply absent and the percentage describes only the code
        // that was already tested.
        include: ['src/**/*.{ts,tsx}'],
        exclude: ['src/**/*.test.tsx', 'src/main.tsx', 'src/vite-env.d.ts'],
        reporter: ['text-summary', 'html', 'json-summary'],
        // Report only, like mutation testing: no threshold fails a build until
        // the baseline is understood.
        thresholds: {},
      },
    },
    plugins: [
      react(),
      mode !== 'test' &&
        checker({
          typescript: true,
          eslint: {
            lintCommand: 'eslint "./src/**/*.{ts,tsx}"',
          },
        }),
      viteSingleFile({
        inlinePattern: ['**/*.css'],
        useRecommendedBuildConfig: false,
      }),
    ],
    build: {
      cssCodeSplit: false,
      sourcemap: true,
    },
    css: {
      postcss: {
        plugins: mode === 'production' ? [...[purge]] : [],
      },
    },
  } as UserConfig;
});
