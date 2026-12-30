import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";

const LIMITS = { functionLines: 40, depth: 3, parameters: 4 };

const config = [
  {
    ignores: [".next/**", "test-results/**", "next-env.d.ts", "src/lib/api/schema.d.ts"],
  },
  ...nextVitals,
  ...nextTypescript,
  {
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-unused-vars": "error",
      "max-depth": ["error", LIMITS.depth],
      "max-lines-per-function": ["error", LIMITS.functionLines],
      "max-params": ["error", LIMITS.parameters],
      "no-console": "error",
      "no-empty": ["error", { allowEmptyCatch: false }],
    },
  },
  {
    // Network calls go through lib/api only (guidelines §8).
    files: ["src/**"],
    ignores: ["src/lib/api/**"],
    rules: { "no-restricted-globals": ["error", "fetch", "EventSource"] },
  },
  {
    // A describe block is a list of tests, not one long function.
    files: ["tests/**"],
    rules: { "max-lines-per-function": "off" },
  },
];

export default config;
