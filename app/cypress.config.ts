import { defineConfig } from 'cypress';
import { execFileSync } from 'node:child_process';

export default defineConfig({
  // Public, non-secret test configuration. Set E2E_KUBERNETES=true to run the
  // same specs against a cluster instead of the local Docker daemon.
  expose: {
    kubernetes: process.env.E2E_KUBERNETES === 'true',
  },
  e2e: {
    baseUrl: 'http://localhost:8000',
    defaultCommandTimeout: 30000,
    setupNodeEvents(on) {
      on('task', {
        cleanupServer({
          name,
          kubernetes,
        }: {
          name: string;
          kubernetes: boolean;
        }) {
          if (kubernetes) {
            execFileSync('kubectl', [
              'delete',
              'deployment',
              name,
              '-n',
              process.env.KUBERNETES_NAMESPACE ?? 'default',
            ]);
          } else {
            execFileSync('docker', ['rm', name]);
            execFileSync('docker', ['volume', 'rm', name]);
          }

          return null;
        },
      });
    },
  },
  video: false,
});
