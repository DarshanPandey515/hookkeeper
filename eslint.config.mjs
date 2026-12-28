import javascript from "@eslint/js";
import globals from "globals";
import typescript from "typescript-eslint";

const effectMessage =
  "useEffect is banned in product code. It obscures synchronization ownership. Instead: derive state, use event handlers, query ownership, or shared/hooks. Do not work around this rule.";
const timerMessage =
  "Browser scheduling is banned in product code. It hides lifecycle conflicts. Instead: use query ownership or explicit state transitions. Do not work around this rule.";
const boundaryMessage =
  "Feature internals are private. They couple implementations. Instead: import the feature public interface. Do not work around this rule.";
const features = [
  "connections",
  "attention",
  "event_history",
  "customer_impact",
  "recovery",
  "simulator",
  "demo_access",
];
const effectImports = [
  { name: "react", importNames: ["useEffect"], message: effectMessage },
];

export default typescript.config(
  { ignores: ["node_modules/**", ".venv/**"] },
  javascript.configs.recommended,
  ...typescript.configs.strict,
  {
    files: ["frontend/**/*.ts", "frontend/**/*.tsx", "eslint.config.mjs"],
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    linterOptions: {
      noInlineConfig: true,
      reportUnusedDisableDirectives: "error",
    },
    rules: {
      "no-warning-comments": ["error", { terms: [""], location: "anywhere" }],
      "max-lines": ["error", 300],
      complexity: ["error", 8],
      "no-eval": "error",
      "no-new-func": "error",
      "no-restricted-imports": ["error", { paths: effectImports }],
      "no-restricted-globals": [
        "error",
        ...[
          "setTimeout",
          "setInterval",
          "requestAnimationFrame",
          "requestIdleCallback",
        ].map((name) => ({ name, message: timerMessage })),
      ],
      "no-restricted-syntax": [
        "error",
        {
          selector: "MemberExpression[property.name='useEffect']",
          message: effectMessage,
        },
        {
          selector:
            "MemberExpression[property.name=/^(setTimeout|setInterval|requestAnimationFrame|requestIdleCallback)$/]",
          message: timerMessage,
        },
      ],
    },
  },
  ...features.map((owner) => ({
    files: [`frontend/src/features/${owner}/**/*.{ts,tsx}`],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          paths: effectImports,
          patterns: features
            .filter((feature) => feature !== owner)
            .map((feature) => ({
              group: [`@features/${feature}/*`, `**/${feature}/*`],
              message: boundaryMessage,
            })),
        },
      ],
    },
  })),
  {
    files: ["frontend/src/shared/hooks/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": "off",
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "MemberExpression[property.name=/^(setTimeout|setInterval|requestAnimationFrame|requestIdleCallback)$/]",
          message: timerMessage,
        },
      ],
    },
  },
);
