// Generates src/api/contracts.gen.ts from docs/w5/openapi.json (and offline W0 domain schemas in contracts/schemas). Never edit the output.
import { compile } from 'json-schema-to-typescript';
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';

const schemaDir = new URL('../../contracts/schemas/', import.meta.url);
const openApiUrl = new URL('../../docs/w5/openapi.json', import.meta.url);
export const outputPath = fileURLToPath(new URL('../src/api/contracts.gen.ts', import.meta.url));

const read = async (name) => JSON.parse(await readFile(new URL(name, schemaDir), 'utf8'));
const skippedOpenApiSchemas = new Set(['HTTPValidationError', 'ValidationError']);

/** Drops Pydantic's per-property titles (they would become noise aliases) and repoints refs. */
function normalise(node) {
  if (Array.isArray(node)) return node.map(normalise);
  if (!node || typeof node !== 'object') return node;
  // Keywords beside a $ref (default, description) would make the compiler clone the type.
  if (node.$ref) {
    return {
      $ref: node.$ref
        .replace('#/$defs/', '#/definitions/')
        .replace('#/components/schemas/', '#/definitions/'),
    };
  }
  const out = {};
  for (const [key, value] of Object.entries(node)) {
    if (key === '$defs' || (key === 'title' && typeof value === 'string')) continue;
    // Property names are user data, not schema keywords: keep them even if called "title".
    if (key === 'properties') {
      out[key] = Object.fromEntries(Object.entries(value).map(([k, v]) => [k, normalise(v)]));
    } else out[key] = normalise(value);
  }
  return out;
}

export async function generate() {
  const index = await read('index.json');
  const openApi = JSON.parse(await readFile(openApiUrl, 'utf8'));
  const definitions = {};
  const add = (name, schema, from, allowOverride = false) => {
    const next = normalise(schema);
    if (
      !allowOverride &&
      definitions[name] &&
      JSON.stringify(definitions[name]) !== JSON.stringify(next)
    ) {
      throw new Error(`Schema "${name}" differs between files (seen again in ${from})`);
    }
    definitions[name] = next;
  };

  for (const file of Object.values(index.schemas).sort()) {
    const schema = await read(file);
    for (const [name, def] of Object.entries(schema.$defs ?? {})) add(name, def, file);
    const { $defs, ...root } = schema;
    add(schema.title, root, file);
  }

  // Authoritative HTTP route contracts come from the generated backend OpenAPI specification.
  for (const [name, schema] of Object.entries(openApi.components?.schemas ?? {})) {
    if (skippedOpenApiSchemas.has(name)) continue;
    for (const [defName, def] of Object.entries(schema.$defs ?? {})) {
      add(defName, def, 'docs/w5/openapi.json', true);
    }
    const { $defs, ...root } = schema;
    add(name, root, 'docs/w5/openapi.json', true);
  }

  const sorted = Object.fromEntries(Object.entries(definitions).sort(([a], [b]) => a.localeCompare(b)));
  const named = Object.fromEntries(Object.entries(sorted).map(([name, def]) => [name, { ...def, title: name }]));

  return compile({ title: 'ContractRoot', type: 'object', additionalProperties: false, definitions: named }, 'ContractRoot', {
    unreachableDefinitions: true,
    additionalProperties: false,
    bannerComment: '/* Generated from docs/w5/openapi.json and contracts/schemas by scripts/gen-types.mjs. Do not edit. */',
    style: { singleQuote: true, printWidth: 110 },
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  await writeFile(outputPath, await generate(), 'utf8');
  console.log(`wrote ${outputPath}`);
}
