import js from "@eslint/js";
import globals from "globals";
import tseslint from "typescript-eslint";
import reactHooks from "eslint-plugin-react-hooks";

/**
 * Shared ESLint flat configuration for Synoptix TypeScript/React packages.
 * Usage: export { default } from "@synoptix/config/eslint.config.mjs";
 */
const config = tseslint.config(
  {
    ignores: [
      "**/node_modules/**",
      "**/.next/**",
      "**/dist/**",
      "**/target/**",
      "**/out/**",
      "**/coverage/**",
      "**/*.d.ts",
      "**/public/*.worker.min.mjs",
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.{ts,tsx,mts,cts,js,mjs,cjs}"],
    languageOptions: {
      globals: { ...globals.browser, ...globals.node },
    },
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
      ],
      "@typescript-eslint/consistent-type-imports": [
        "error",
        { prefer: "type-imports" },
      ],
      // Browser-storage hydration and external engine/pdf.js synchronization legitimately
      // update React state from effects after mount.
      "react-hooks/set-state-in-effect": "off",
    },
  },
);

export default config;
