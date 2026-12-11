// 公開スクリプトの非同期処理とDOM操作を構文木で検査する。
const {execFileSync} = require("node:child_process");
const {readFileSync} = require("node:fs");
const {parse} = require("acorn");
const requested = process.argv[2];
const errors = [];

function name(node) {
    if (!node) return "";
    if (node.type === "Identifier") return node.name;
    if (node.type === "Literal") return String(node.value);
    if (node.type === "MemberExpression") return name(node.object) + "." + name(node.property);
    return "";
}

function check(path, source) {
    const comments = [];
    const tree = parse(source, {ecmaVersion: "latest", sourceType: "module", locations: true, onComment: comments});
    const promiseBatches = ["Promise.all", "Promise.allSettled", "Promise.any", "Promise.race"];
    const asynchronous = new Set(["fetch", "window.fetch", ...promiseBatches, "Promise.reject", "Promise.resolve"]);
    function walk(node, visit, parents = []) {
        if (!node || !node.type) return;
        visit(node, parents);
        for (const value of Object.values(node)) {
            if (Array.isArray(value)) value.forEach(child => walk(child, visit, [...parents, node]));
            else if (value && value.type) walk(value, visit, [...parents, node]);
        }
    }
    walk(tree, (n, ancestors) => {
        if (!n.async) return;
        const binding = name(n.id || ancestors.at(-1)?.id);
        if (binding) asynchronous.add(binding);
    });
    function report(rule, n, remedy) {
        if (requested === rule) errors.push(path + ":" + n.loc.start.line + " " + remedy);
    }
    for (const c of comments) if (/@ts-ignore\b/.test(c.value)) report("ignore",c,"型の不一致を修正してください");
    walk(tree, (n, ancestors) => {
        const fn = name(n.callee);
        if (promiseBatches.includes(fn)) {
            const arg = n.arguments[0];
            if (arg?.type !== "ArrayExpression" || arg.elements.length > 16 || arg.elements.some(e => e?.type === "SpreadElement"))
                report("concurrency",n,"同時実行を16件以下の固定バッチにしてください");
        }
        if (n.type === "ExpressionStatement" && (asynchronous.has(name(n.expression.callee)) ||
            /\.(then|finally)$/.test(name(n.expression.callee)) || name(n.expression.callee) === "Promise"))
            report("promise",n,"Promiseをawait、returnまたはcatchで処理してください");
        if (["eval","window.eval","Function","window.Function"].includes(fn)) report("eval",n,"文字列からの動的実行を削除してください");
        if ((n.type === "AssignmentExpression" && /\.(innerHTML|outerHTML)$/.test(name(n.left))) || fn.endsWith(".insertAdjacentHTML"))
            report("html",n,"文字列はtextContentまたはDOM要素として渡してください");
        if (n.type === "ExportDefaultDeclaration") report("export",n,"名前付きエクスポートを使用してください");
        if (["window.addEventListener","document.addEventListener"].includes(fn) && ancestors.some(a =>
            a.type === "FunctionDeclaration" || a.type === "MethodDefinition" || ((a.type === "FunctionExpression" ||
            a.type === "ArrowFunctionExpression") && !ancestors.some(p => p.type === "CallExpression" && p.callee === a)))) {
            const options = n.arguments[2]?.properties || [];
            if (!options.some(p => name(p.key) === "signal" || (name(p.key) === "once" && p.value.value === true)))
                report("lifetime",n,"再登録されるリスナーにAbortSignalまたはonceを指定してください");
        }
    });
}

const paths = execFileSync("git",["ls-files","-z","packages/frontend/public/*.js"],{encoding:"utf8"}).split("\0").filter(Boolean);
if (!paths.length) throw new Error("公開スクリプトがありません");
for (const path of paths) check(path, readFileSync(path,"utf8"));
if (errors.length) throw new Error(errors.join("\n"));
