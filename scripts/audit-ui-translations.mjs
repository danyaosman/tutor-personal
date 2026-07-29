import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

const root = process.cwd();
const uiPath = path.join(root, "src", "lib", "edumindUi.tsx");
const uiSource = ts.createSourceFile(
  uiPath,
  fs.readFileSync(uiPath, "utf8"),
  ts.ScriptTarget.Latest,
  true,
  ts.ScriptKind.TSX,
);

const translated = new Set();

function propertyName(node) {
  if (ts.isIdentifier(node) || ts.isStringLiteral(node) || ts.isNumericLiteral(node)) {
    return node.text;
  }
  return "";
}

function collectTranslationKeys(node) {
  if (
    ts.isVariableDeclaration(node) &&
    ts.isIdentifier(node.name) &&
    [
      "translations",
      "extraTranslations",
      "completeUiTranslations",
      "curriculumEntityTranslations",
    ].includes(node.name.text) &&
    node.initializer &&
    ts.isObjectLiteralExpression(node.initializer)
  ) {
    for (const property of node.initializer.properties) {
      if (ts.isPropertyAssignment(property)) translated.add(propertyName(property.name));
    }
  }
  ts.forEachChild(node, collectTranslationKeys);
}

collectTranslationKeys(uiSource);

const sourceFiles = [];
for (const directory of ["src/routes", "src/components"]) {
  const absoluteDirectory = path.join(root, directory);
  const pending = [absoluteDirectory];
  while (pending.length) {
    const current = pending.pop();
    for (const entry of fs.readdirSync(current, { withFileTypes: true })) {
      const entryPath = path.join(current, entry.name);
      if (entry.isDirectory()) pending.push(entryPath);
      else if (entry.name.endsWith(".tsx")) sourceFiles.push(entryPath);
    }
  }
}

const candidates = new Map();
const ignoredAttributes = new Set([
  "className",
  "to",
  "variant",
  "size",
  "name",
  "type",
  "value",
  "defaultValue",
  "side",
  "align",
  "method",
  "accept",
]);

function normalize(value) {
  return value.replace(/\s+/g, " ").trim();
}

function looksLikeUiText(value) {
  if (!value || !/[A-Za-z]/.test(value)) return false;
  if (/^(https?:|\/|\.|#|\[|--)/.test(value)) return false;
  if (/^(application|text)\//.test(value)) return false;
  if (/^[a-z0-9_-]+$/.test(value)) return false;
  if (/[{}[\]=]/.test(value)) return false;
  if (
    /(^| )(flex|grid|text-|bg-|border|rounded|p[trblxy]?-|m[trblxy]?-|w-|h-|items-|justify-|gap-|shadow|hover:|focus:|sm:|md:|lg:|rtl:|absolute|relative|fixed|overflow|transition|cursor|opacity|leading|tracking|font-|whitespace|truncate|z-|inset-|top-|bottom-|left-|right-|translate-|rotate-|select-|shrink-|grow|space-)/.test(
      value,
    )
  ) {
    return false;
  }
  return true;
}

function addCandidate(value, file, line) {
  const text = normalize(value);
  if (!looksLikeUiText(text) || translated.has(text)) return;
  const places = candidates.get(text) ?? [];
  places.push(`${path.relative(root, file)}:${line}`);
  candidates.set(text, places);
}

for (const file of sourceFiles) {
  const source = ts.createSourceFile(
    file,
    fs.readFileSync(file, "utf8"),
    ts.ScriptTarget.Latest,
    true,
    ts.ScriptKind.TSX,
  );

  function lineOf(node) {
    return source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1;
  }

  function collectExpressionStrings(node) {
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
      addCandidate(node.text, file, lineOf(node));
      return;
    }
    ts.forEachChild(node, collectExpressionStrings);
  }

  function visit(node) {
    if (ts.isJsxText(node)) {
      addCandidate(node.text, file, lineOf(node));
    } else if (
      ts.isJsxAttribute(node) &&
      !ignoredAttributes.has(node.name.text) &&
      node.initializer &&
      ts.isStringLiteral(node.initializer)
    ) {
      addCandidate(node.initializer.text, file, lineOf(node));
    } else if (
      ts.isJsxExpression(node) &&
      node.expression &&
      !(
        ts.isJsxAttribute(node.parent) &&
        ignoredAttributes.has(node.parent.name.text)
      )
    ) {
      collectExpressionStrings(node.expression);
    } else if (
      ts.isCallExpression(node) &&
      ts.isPropertyAccessExpression(node.expression) &&
      node.expression.expression.getText(source) === "window" &&
      ["alert", "confirm"].includes(node.expression.name.text)
    ) {
      for (const argument of node.arguments) collectExpressionStrings(argument);
    }
    ts.forEachChild(node, visit);
  }

  visit(source);
}

if (candidates.size) {
  console.error(`Missing Arabic UI translations: ${candidates.size}`);
  for (const [text, places] of [...candidates].sort(([a], [b]) => a.localeCompare(b))) {
    console.error(`- ${JSON.stringify(text)} (${places.slice(0, 3).join(", ")})`);
  }
  process.exitCode = 1;
} else {
  console.log(`All audited UI text has Arabic translations (${translated.size} keys checked).`);
}
