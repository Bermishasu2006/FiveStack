import {readFile} from 'node:fs/promises';
import {resources} from '../src/i18n/resources.js';

const languages = Object.keys(resources);
const base = new Set(Object.keys(resources.en));
const errors = [];
for (const language of languages.filter(language => language !== 'en')) {
  const keys = new Set(Object.keys(resources[language]));
  for (const key of base) if (!keys.has(key)) errors.push(`${language} missing resource: ${key}`);
  for (const key of keys) if (!base.has(key)) errors.push(`${language} has unused extra resource: ${key}`);
}

const app = await readFile(new URL('../src/App.jsx', import.meta.url), 'utf8');
const literalKeys = [...app.matchAll(/\bt\(['"]([^'"]+)['"]\)/g)].map(match => match[1]);
for (const key of new Set(literalKeys)) {
  if (!base.has(key)) errors.push(`English resource missing for App translation key: ${key}`);
}

if (errors.length) {
  console.error(errors.join('\n'));
  process.exitCode = 1;
} else {
  console.log(`i18n verified: ${languages.length} languages, ${base.size} matching keys, ${new Set(literalKeys).size} App translation calls.`);
}
