"""公共构件：expected 枚举、字段类型清单、用例结构构造器。

_generic_cases / _format_cases / TestCaseFactory 门面共用的内部模块。
"""

from collections.abc import Callable

# ========== expected 枚举（断言层按此分发；详细语义见 TestCaseFactory 类 docstring） ==========
EXPECTED_SUCCESS = "success"
EXPECTED_ERROR = "error"
EXPECTED_SANITIZED = "sanitized"
EXPECTED_NORMALIZED = "normalized"
EXPECTED_TRUNCATED = "truncated"
EXPECTED_ENUM = frozenset(
    {
        EXPECTED_SUCCESS,
        EXPECTED_ERROR,
        EXPECTED_SANITIZED,
        EXPECTED_NORMALIZED,
        EXPECTED_TRUNCATED,
    }
)

FIELD_TYPES = (
    "text",
    "email",
    "phone",
    "number",
    "url",
    "date",
    "time",
    "datetime",
    "password",
    "tags",
    "textarea",
    "idcard",
    "bankcard",
    "color",
    "plate",
    "ip",
    "json",
    "xml",
)


def make_adder(cases: list[dict], field_name: str) -> Callable[..., None]:
    """返回 add() 闭包：按统一结构 {case_name, value, expected[, expected_tags]} 追加用例"""

    def add(
        name: str, value: str, expected: str, expected_tags: list[str] | None = None
    ) -> None:
        case: dict = {
            "case_name": f"{field_name}_{name}",
            "value": value,
            "expected": expected,
        }
        if expected_tags is not None:
            case["expected_tags"] = expected_tags
        cases.append(case)

    return add
