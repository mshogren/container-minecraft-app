export default {
  '*': ['prettier --ignore-unknown --write'],
  '**/*.{js,jsx,ts,tsx,graphql}': ['eslint'],
  '**/*.{ts,tsx}': [() => 'tsc -p tsconfig.json --noEmit'],
};
