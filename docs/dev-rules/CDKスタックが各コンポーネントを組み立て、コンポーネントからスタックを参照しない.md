# CDKスタックが各コンポーネントを組み立て、コンポーネントからスタックを参照しない。

ルールID：`DEV-152`

## 判定ツール

- `tests/architecture/infra/test_stack.py::test_components_do_not_import_the_stack`
