/**
 * @type {import('semantic-release').GlobalConfig}
 */
export default {
  // Both names while the default branch is renamed; drop 'master' afterwards.
  branches: ['master', 'main'],
  plugins: [
    '@semantic-release/commit-analyzer',
    {
      preset: 'conventionalcommits',
      releaseRules: [
        { type: 'chore', release: 'patch' },
      ], 
    },
    '@semantic-release/release-notes-generator',
  ]  
};