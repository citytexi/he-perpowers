"""화면 모델 0.2 스키마와 부분 검증기 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k model_validate"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
if str(PLUGIN / "scripts") not in sys.path:
    sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import yamlio  # noqa: E402
from screen_spec.model import migrate as model_migrate  # noqa: E402
from screen_spec.model import schema as model_schema  # noqa: E402
from screen_spec.model.validate import UnsupportedKeyword, check_schema, validate  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures" / "model-0.2"
MODEL = FX / "A-001-스플래시-기획-v0.1.0.screen.yaml"
EXPECT = "# expect: "


def _expected(path):
    """파일 첫 줄부터 이어지는 `# expect: <경로>: <이유>` 주석을 읽는다."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith(EXPECT):
            break
        out.append(line[len(EXPECT):])
    return out


def _lines(errors):
    return [f"{p}: {r}" for p, r in errors]


class SchemaConstantsTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(model_schema.SCHEMA_VERSION, "0.3")
        self.assertEqual(model_schema.READABLE_SCHEMA_VERSIONS, ("0.1", "0.2", "0.3"))
        self.assertEqual(model_schema.ELEMENT_TYPES, ("container", "text", "button", "link", "input",
                                                      "image", "list", "loading", "icon", "custom"))

    def test_schema_matches_constants(self):
        schema = model_schema.load_schema()
        self.assertIs(schema, model_schema.load_schema("0.3"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["schema_version"], {"const": model_schema.SCHEMA_VERSION})
        enum = schema["$defs"]["element"]["properties"]["type"]["enum"]
        self.assertEqual(tuple(enum), model_schema.ELEMENT_TYPES)
        # 0.1→0.2 변환의 종류 목록은 최신 목록과 따로 고정하고, 0.2 스키마와 같아야 한다
        self.assertEqual(model_migrate.TYPES_0_2, tuple(model_schema.load_schema("0.2")["$defs"]["element"]
                                                        ["properties"]["type"]["enum"]))


class ValidateTest(unittest.TestCase):
    def test_fixture_valid(self):
        model = yamlio.load_file(MODEL)
        self.assertEqual(validate(model, model_schema.load_schema("0.2")), [])

    def test_invalid_cases(self):
        files = sorted((FX / "invalid").glob("*.yaml"))
        self.assertEqual(len(files), 12)
        schema = model_schema.load_schema("0.2")
        for path in files:
            with self.subTest(path.name):
                expected = _expected(path)
                self.assertTrue(expected, "기대값 주석이 없다")
                self.assertEqual(_lines(validate(yamlio.load_file(path), schema)), expected)

    def test_depth_limit(self):
        model = yamlio.load_file(MODEL)
        node = {"id": "leaf", "type": "text"}
        for i in range(70):
            node = {"id": f"box-{i}", "type": "container", "children": [node]}
        model["elements"] = [node]
        errors = validate(model, model_schema.load_schema("0.2"))
        self.assertEqual(len(errors), 1, errors)
        self.assertEqual(errors[0][1], "너무 깊게 중첩됐다(64단계 초과)")
        self.assertEqual(errors[0][0], "elements[0]" + ".children[0]" * 65)
        # 깊이 0~64(요소 65개)는 그대로 검사한다
        node = {"id": "leaf", "type": "text"}
        for i in range(64):
            node = {"id": f"box-{i}", "type": "container", "children": [node]}
        model["elements"] = [node]
        self.assertEqual(validate(model, model_schema.load_schema("0.2")), [])

    def test_unsupported_keyword(self):
        with self.assertRaises(UnsupportedKeyword):
            validate(1, {"type": "integer", "multipleOf": 2})
        with self.assertRaises(UnsupportedKeyword):
            check_schema({"$ref": "other.json#/x"})

    def test_schemas_use_only_supported_keywords(self):
        for version in ("0.2", "0.3"):
            with self.subTest(version=version):
                check_schema(model_schema.load_schema(version))

    def test_schema_uses_only_supported(self):
        schema = model_schema.load_schema()
        check_schema(schema)
        validate(None, schema)

    def test_document_order(self):
        schema = {"type": "object", "properties": {"b": {"type": "string"}, "a": {"type": "string"}}}
        self.assertEqual(validate({"a": 1, "b": 2}, schema),
                         [("a", "문자열이어야 한다"), ("b", "문자열이어야 한다")])

    def test_type_only_one_of(self):
        schema = {"oneOf": [{"type": "string"}, {"type": "integer"}]}
        self.assertEqual(validate(True, schema), [("(최상위)", "문자열 또는 정수여야 한다")])
        self.assertEqual(validate(1, {"oneOf": [{"type": "integer"}, {"type": "number"}]}),
                         [("(최상위)", "여러 형식에 동시에 맞는다")])

    def test_text_mapping_number(self):
        model = yamlio.load_file(MODEL)
        model["elements"][1]["children"][0]["props"]["text"]["offline"] = 1.0
        self.assertEqual(_lines(validate(model, model_schema.load_schema("0.2"))),
                         ["elements[1].children[0].props.text: 문자열 또는 문자열 매핑이어야 한다"])

    def test_min_properties(self):
        model = yamlio.load_file(MODEL)
        model["elements"][1]["children"][1]["props"]["max_length"] = {}
        self.assertEqual(_lines(validate(model, model_schema.load_schema("0.2"))),
                         ["elements[1].children[1].props.max_length: 필드가 1개 이상 있어야 한다"])

    def test_false_without_context(self):
        self.assertEqual(validate({"x": 1}, {"properties": {"x": False}}), [("x", "이 위치에 쓸 수 없다")])


if __name__ == "__main__":
    unittest.main()
