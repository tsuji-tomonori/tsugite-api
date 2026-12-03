// JavaScriptの宣言名を構文木から取得して用語集と照合する。
const { readFileSync } = require("node:fs");
const { execFileSync } = require("node:child_process");
const { parse } = require("acorn");

const terms = JSON.parse(readFileSync("docs/requirements/terms.json", "utf8"));
const errors = [];

function check(name, isClass, path, line) {
    const pattern = isClass ? /^[A-Z][A-Za-z0-9]*$/ : /^[a-z][A-Za-z0-9]*$/;
    if (!pattern.test(name)) errors.push(`${path}:${line} ${name} の表記を確認してください`);
    const words = name.replace(/([A-Z])([A-Z][a-z])/g, "$1_$2")
        .replace(/([a-z0-9])([A-Z])/g, "$1_$2").toLowerCase();
    for (const { english, aliases = [] } of Object.values(terms)) {
        for (const alias of aliases) {
            if (("_" + words + "_").includes("_" + alias + "_")) {
                errors.push(`${path}:${line} ${name} の ${alias} には ${english} を使用してください`);
            }
        }
    }
}

function visit(node, path) {
    if (!node || typeof node !== "object") return;
    if (path.startsWith("packages/frontend/public/") && (
        (node.type === "Identifier" && node.name === "console") ||
        (node.type === "Literal" && node.value === "console")
    )) errors.push(`${path}:${node.loc.start.line} ブラウザーのログは共通の出力関数を使ってください`);
    if (["ClassDeclaration", "ClassExpression", "FunctionDeclaration", "FunctionExpression"].includes(node.type) && node.id) {
        check(node.id.name, node.type.startsWith("Class"), path, node.loc.start.line);
    }
    if (["VariableDeclarator", "Property", "MethodDefinition", "PropertyDefinition", "AssignmentExpression"].includes(node.type)) {
        const value = node.init || node.value || node.right;
        const key = node.id || node.key || node.left?.property || node.left;
        if (value && ["ArrowFunctionExpression", "FunctionExpression", "ClassExpression"].includes(value.type) && key && !node.computed) {
            const name = key.name ?? key.value;
            if (typeof name === "string") check(name, value.type === "ClassExpression", path, node.loc.start.line);
        }
    }
    for (const child of Object.values(node)) {
        if (Array.isArray(child)) child.forEach(item => visit(item, path));
        else if (child?.type) visit(child, path);
    }
}

const files = execFileSync("git", ["ls-files", "-z", "*.js", "*.mjs", "*.cjs"], { encoding: "utf8" });
for (const path of files.split("\0").filter(Boolean)) {
    const tree = parse(readFileSync(path, "utf8"), {
        ecmaVersion: "latest", sourceType: path.endsWith(".cjs") ? "commonjs" : "module", locations: true,
    });
    visit(tree, path);
}
if (errors.length) throw new Error(errors.join("\n"));
