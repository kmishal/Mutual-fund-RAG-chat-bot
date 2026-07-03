import { FlatCompat } from "@eslint/eslintrc";
import js from "@eslint/js";
import { fileURLToPath } from "node:url";
import path from "node:path";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const compat = new FlatCompat({
  baseDirectory: __dirname,
});

const eslintConfig = [
  {
    ignores: [".next/**", "coverage/**", "node_modules/**", "out/**"],
  },
  js.configs.recommended,
  ...compat.extends("next/core-web-vitals"),
];

export default eslintConfig;
