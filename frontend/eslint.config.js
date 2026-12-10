import { defineConfigWithVueTs, vueTsConfigs } from '@vue/eslint-config-typescript'
import pluginVue from 'eslint-plugin-vue'

export default defineConfigWithVueTs(
  { ignores: ['dist/**', 'node_modules/**', 'src/api/schema.d.ts'] },
  pluginVue.configs['flat/recommended'],
  vueTsConfigs.recommended,
  {
    rules: {
      // Layout and formatting are not lint concerns here; correctness rules stay on.
      'vue/max-attributes-per-line': 'off',
      'vue/singleline-html-element-content-newline': 'off',
      'vue/html-self-closing': 'off',
      // Optional TypeScript props are intentionally undefined by default.
      'vue/require-default-prop': 'off',
      'vue/multi-word-component-names': ['error', { ignores: ['Badge', 'Button', 'Card', 'Input', 'Label', 'Textarea'] }],
    },
  },
)
