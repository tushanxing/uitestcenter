"""TestCaseFactory 生成数据集的正确性测试"""

import base64
import json as jsonlib
import unicodedata
import xml.etree.ElementTree as ET

import pytest

from uitestcenter.TestCaseFactory._format_cases import build_format_cases
from uitestcenter.TestCaseFactory._generic_cases import build_generic_cases
from uitestcenter.TestCaseFactory.TestCaseFactory import TestCaseFactory

EXPECTED_ENUM = {"success", "error", "sanitized", "normalized", "truncated"}


def _by_name(cases: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {c["case_name"]: c for c in cases}


def test_required_field_empty_value_is_error():
    cases = build_generic_cases("用户名", max_length=20, is_required=True)
    case = _by_name(cases)["用户名_空值校验"]
    assert case["value"] == ""
    assert case["expected"] == "error"


def test_optional_field_empty_value_is_success():
    cases = build_generic_cases("备注", is_required=False)
    case = _by_name(cases)["备注_空值合法"]
    assert case["value"] == ""
    assert case["expected"] == "success"


def test_required_pure_spaces_rejected():
    cases = build_generic_cases("用户名", is_required=True)
    assert _by_name(cases)["用户名_纯空格"]["expected"] == "error"


def test_max_length_boundaries():
    cases = build_generic_cases("昵称", max_length=10, is_required=True)
    by_name = _by_name(cases)
    assert len(by_name["昵称_最大长度减一"]["value"]) == 9
    assert by_name["昵称_最大长度减一"]["expected"] == "success"
    assert len(by_name["昵称_恰好最大长度"]["value"]) == 10
    assert by_name["昵称_恰好最大长度"]["expected"] == "success"
    assert len(by_name["昵称_超出最大长度"]["value"]) == 11
    assert by_name["昵称_超出最大长度"]["expected"] == "error"


def test_min_length_boundaries():
    cases = build_generic_cases("密码", max_length=16, is_required=True, min_length=6)
    by_name = _by_name(cases)
    assert len(by_name["密码_低于最小长度"]["value"]) == 5
    assert by_name["密码_低于最小长度"]["expected"] == "error"
    assert len(by_name["密码_恰好最小长度"]["value"]) == 6
    assert by_name["密码_恰好最小长度"]["expected"] == "success"


def test_cjk_and_emoji_boundary_counted_by_codepoints():
    cases = build_generic_cases("昵称", max_length=10, is_required=True)
    by_name = _by_name(cases)
    assert len(by_name["昵称_中文恰好最大长度"]["value"]) == 10
    assert len(by_name["昵称_中文超出最大长度"]["value"]) == 11
    assert len(by_name["昵称_emoji恰好最大长度"]["value"]) == 10


def test_fixed_length_field_has_no_conflict():
    """定长字段（min == max，如手机号）：不得生成 max-1 的 success 用例与 min-1 的 error 用例冲突"""
    cases = build_generic_cases(
        "手机号", max_length=11, is_required=True, min_length=11
    )
    names = {c["case_name"] for c in cases}
    assert "手机号_最大长度减一" not in names
    assert "手机号_单字符" not in names
    assert "手机号_首尾空格" not in names  # 5+11 字符必然超出 max=11，无法构造合法用例
    assert _by_name(cases)["手机号_低于最小长度"]["expected"] == "error"


def test_no_conflicting_expectations_for_same_value():
    """同一输入值不允许出现两个矛盾的 expected"""
    for kwargs in (
        {"max_length": 20, "is_required": True},
        {"max_length": 11, "is_required": True, "min_length": 11},
        {"is_required": False},
        {"max_length": 50, "is_required": True, "min_length": 6},
    ):
        cases = build_generic_cases("字段", **kwargs)
        seen: dict[str, str] = {}
        for c in cases:
            if c["value"] in seen:
                assert seen[c["value"]] == c["expected"], (
                    f"{kwargs}: 值 {c['value']!r} 在 {c['case_name']} 中预期冲突"
                )
            seen[c["value"]] = c["expected"]


def test_security_cases_always_present():
    cases = build_generic_cases("搜索框")
    names = {c["case_name"] for c in cases}
    for required in (
        "搜索框_XSS脚本注入",
        "搜索框_XSS事件注入",
        "搜索框_XSS实体绕过",
        "搜索框_SQL注入_永真式",
        "搜索框_SQL注入_堆叠删表",
        "搜索框_路径穿越_unix",
        "搜索框_换行注入",
        "搜索框_空字节截断",
        "搜索框_模板注入",
    ):
        assert required in names
    sanitized = [c for c in cases if c["expected"] == "sanitized"]
    assert len(sanitized) >= 25


def test_all_cases_well_formed_and_unique():
    cases = build_generic_cases("地址", max_length=100, is_required=True, min_length=5)
    names = [c["case_name"] for c in cases]
    assert len(names) == len(set(names)), "case_name 重复"
    for c in cases:
        assert set(c.keys()) == {"case_name", "value", "expected"}
        assert c["expected"] in EXPECTED_ENUM
        assert isinstance(c["value"], str)
        assert c["case_name"].startswith("地址_")


def test_invisible_chars_expect_normalized():
    by_name = _by_name(build_generic_cases("昵称", is_required=True))
    assert by_name["昵称_不可见_零宽空格"]["value"] == "abc\u200bdef"
    assert by_name["昵称_不可见_零宽连接符"]["value"] == "abc\u200ddef"
    assert by_name["昵称_不可见_BOM头"]["value"] == "\ufeffabc"
    assert by_name["昵称_不可见_双向覆盖"]["value"] == "abc\u202edef"
    for name in (
        "昵称_不可见_零宽空格",
        "昵称_不可见_零宽连接符",
        "昵称_不可见_BOM头",
        "昵称_不可见_双向覆盖",
        "昵称_空白_全角空格",
        "昵称_规范化_组合字符",
    ):
        assert by_name[name]["expected"] == "normalized"


def test_normalization_values():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_规范化_组合字符"]["value"] == "cafe\u0301"  # NFD 形式，5 码点
    assert len(by_name["昵称_规范化_组合字符"]["value"]) == 5
    assert by_name["昵称_空白_全角空格"]["value"] == "\u3000abc\u3000"
    assert by_name["昵称_同形字_西里尔a"]["value"] == "\u0430dmin"
    assert (
        by_name["昵称_同形字_西里尔a"]["expected"] == "success"
    )  # 无法自动归一，业务层策略
    assert by_name["昵称_IME_全角字母数字"]["value"] == "ＡＢＣ１２３"
    assert by_name["昵称_IME_全角字母数字"]["expected"] == "normalized"


def test_nbsp_only_follows_required_flag():
    required = _by_name(build_generic_cases("昵称", is_required=True))
    assert required["昵称_空白_NBSP纯"]["value"] == "\u00a0\u00a0\u00a0"
    assert required["昵称_空白_NBSP纯"]["expected"] == "error"
    optional = _by_name(build_generic_cases("昵称", is_required=False))
    assert optional["昵称_空白_NBSP纯"]["expected"] == "normalized"
    assert optional["昵称_空白_NBSP内嵌"]["value"] == "abc\u00a0def"
    assert optional["昵称_空白_NBSP内嵌"]["expected"] == "success"


def test_grapheme_and_invalid_codepoint():
    by_name = _by_name(build_generic_cases("昵称"))
    family = by_name["昵称_字素_家庭emoji"]["value"]
    assert family == "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466"
    assert len(family) == 7  # 7 码点
    assert len(family.encode("utf-8")) == 25  # 25 字节
    assert (
        by_name["昵称_字素_国旗emoji"]["value"]
        == "\U0001f1e8\U0001f1f3\U0001f1fa\U0001f1f8"
    )
    lone = by_name["昵称_非法_孤立代理项"]
    assert lone["value"] == "\ud800abc"
    assert lone["expected"] == "sanitized"


def test_fidelity_cases():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_保真_int64精度"]["value"] == "9007199254740993"
    for name in (
        "昵称_保真_int64精度",
        "昵称_保真_超长整数",
        "昵称_保真_科学计数法",
        "昵称_保真_十六进制",
        "昵称_保真_前导零",
        "昵称_保真_NaN",
        "昵称_保真_Infinity",
        "昵称_保真_负零",
        "昵称_保真_布尔字符串",
        "昵称_保真_null字符串",
        "昵称_保真_undefined字符串",
    ):
        assert by_name[name]["expected"] == "success"


def test_downstream_injection_sanitized():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_下游_CSV公式注入"]["value"] == "=cmd|' /C calc'!A0"
    assert by_name["昵称_下游_ANSI转义"]["value"] == "\x1b[31mHACKED\x1b[0m"
    assert by_name["昵称_下游_script闭合"]["value"] == "</script>"
    for name in (
        "昵称_下游_CSV公式注入",
        "昵称_下游_CSV加号公式",
        "昵称_下游_CSV_at公式",
        "昵称_下游_ANSI转义",
        "昵称_下游_script闭合",
        "昵称_不可见_行分隔符",
    ):
        assert by_name[name]["expected"] == "sanitized"


def test_xss_bypass_payloads():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_XSS绕过_大小写混合"]["value"] == "<ScRiPt>alert(1)</ScRiPt>"
    assert (
        by_name["昵称_XSS绕过_嵌套剥离"]["value"] == "<scr<script>ipt>alert(1)</script>"
    )
    assert "ontoggle" in by_name["昵称_XSS绕过_ontoggle事件"]["value"]
    assert "java&#106;avascript" in by_name["昵称_XSS绕过_href实体编码"]["value"]
    assert by_name["昵称_XSS绕过_mXSS变异"]["expected"] == "sanitized"


def test_extended_injection_cases():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_命令注入_反引号"]["value"] == "`whoami`"
    assert by_name["昵称_命令注入_子shell"]["value"] == "$(whoami)"
    assert by_name["昵称_XXE实体注入"]["value"] == (
        '<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>&e;'
    )
    assert by_name["昵称_LDAP注入"]["value"] == "*)(uid=*))(|(uid=*"
    assert by_name["昵称_NoSQL注入"]["value"] == '{"$ne": null}'
    assert by_name["昵称_URL伪协议_javascript"]["value"] == "javascript:alert(1)"
    data_url = by_name["昵称_URL伪协议_data"]["value"]
    assert base64.b64decode(data_url.split(",", 1)[1]) == b"<script>alert(1)</script>"
    for name in (
        "昵称_命令注入_反引号",
        "昵称_命令注入_子shell",
        "昵称_XXE实体注入",
        "昵称_LDAP注入",
        "昵称_NoSQL注入",
        "昵称_URL伪协议_javascript",
        "昵称_URL伪协议_data",
    ):
        assert by_name[name]["expected"] == "sanitized"


def test_multilingual_tab_and_hangul():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_多语言_阿拉伯语"]["value"] == "مرحبا بالعالم"
    assert by_name["昵称_多语言_阿拉伯语"]["expected"] == "success"
    assert by_name["昵称_多语言_泰语"]["value"] == "สวัสดีครับ"
    assert by_name["昵称_不可见_制表符"]["value"] == "abc\tdef"
    assert by_name["昵称_不可见_制表符"]["expected"] == "success"
    jamo = by_name["昵称_规范化_谚文Jamo"]
    assert jamo["value"] == "한"  # 未组合的 Jamo 序列，3 码点
    assert len(jamo["value"]) == 3
    assert jamo["expected"] == "normalized"
    assert unicodedata.normalize("NFC", jamo["value"]) == "한"


def test_fidelity_case_and_emoji_over_max():
    with_max = _by_name(build_generic_cases("昵称", max_length=10))
    assert with_max["昵称_保真_大小写保持"]["value"] == "AbCdEfG"
    assert with_max["昵称_保真_大小写保持"]["expected"] == "success"
    assert len(with_max["昵称_emoji超出最大长度"]["value"]) == 11
    assert with_max["昵称_emoji超出最大长度"]["expected"] == "error"
    without = {c["case_name"] for c in build_generic_cases("昵称")}
    assert "昵称_emoji超出最大长度" not in without


def _fmt(field_type: str) -> dict[str, dict[str, str]]:
    return _by_name(build_format_cases("字段", field_type))


def test_format_text_empty_and_unknown_raises():
    assert build_format_cases("字段", "text") == []
    with pytest.raises(ValueError):
        build_format_cases("字段", "money")


ALL_FORMAT_TYPES = (
    "email",
    "phone",
    "number",
    "url",
    "date",
    "password",
    "time",
    "datetime",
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


def test_format_all_types_well_formed():
    for t in ALL_FORMAT_TYPES:
        cases = build_format_cases("字段", t)
        assert cases, t
        names = [c["case_name"] for c in cases]
        assert len(names) == len(set(names)), t
        for c in cases:
            assert (
                {"case_name", "value", "expected"}
                <= set(c.keys())
                <= {"case_name", "value", "expected", "expected_tags"}
            )
            assert c["expected"] in EXPECTED_ENUM
            assert c["case_name"].startswith("字段_格式_")
            if "expected_tags" in c:
                assert t == "tags"
                assert isinstance(c["expected_tags"], list)


def test_format_email():
    f = _fmt("email")
    assert f["字段_格式_合法"]["value"] == "user@example.com"
    assert f["字段_格式_合法_加号别名"]["value"] == "user+tag@example.com"
    assert f["字段_格式_合法_IDN域名"]["value"] == "user@例え.テスト"
    assert f["字段_格式_合法_大小写混合"]["expected"] == "success"
    for bad in (
        "无at",
        "双at",
        "缺域名",
        "缺local",
        "含空格",
        "连续点",
        "域名连字符开头",
    ):
        assert f[f"字段_格式_非法_{bad}"]["expected"] == "error"
    full = f["字段_格式_全角IME"]["value"]
    assert full == "ｕｓｅｒ＠ｅｘａｍｐｌｅ。ｃｏｍ"
    assert f["字段_格式_全角IME"]["expected"] == "normalized"
    # NFKC 处理全角字母和 ＠；"。"(U+3002) 无 NFKC 映射，需产品自建映射表
    assert unicodedata.normalize("NFKC", full) == "user@example。com"
    assert f["字段_格式_不可见_零宽"]["value"] == "user\u200b@example.com"
    assert f["字段_格式_不可见_零宽"]["expected"] == "normalized"


def test_format_phone():
    f = _fmt("phone")
    assert f["字段_格式_合法_手机号"]["value"] == "13800138000"
    assert f["字段_格式_合法_国家码"]["value"] == "+8613800138000"
    assert f["字段_格式_合法_分隔符"]["expected"] == "normalized"
    assert f["字段_格式_非法_过短"]["value"] == "1380013800"
    assert f["字段_格式_非法_过长"]["value"] == "138001380001"
    assert f["字段_格式_非法_号段"]["expected"] == "error"
    assert f["字段_格式_非法_误贴邮箱"]["value"] == "13800138000@qq.com"
    assert (
        unicodedata.normalize("NFKC", f["字段_格式_全角数字"]["value"]) == "13800138000"
    )
    assert f["字段_格式_不可见_零宽"]["value"] == "138\u200b00138000"


def test_format_number():
    f = _fmt("number")
    assert f["字段_格式_合法_科学计数"]["value"] == "1e5"
    assert f["字段_格式_非法_千分位"]["value"] == "1,000"
    assert f["字段_格式_非法_中文句点"]["value"] == "1。5"
    assert f["字段_格式_全角数字"]["expected"] == "normalized"
    assert unicodedata.normalize("NFKC", f["字段_格式_全角数字"]["value"]) == "123"


def test_format_url():
    f = _fmt("url")
    assert f["字段_格式_危险_javascript"]["value"] == "javascript:alert(1)"
    assert f["字段_格式_危险_javascript"]["expected"] == "sanitized"
    data = f["字段_格式_危险_data"]["value"]
    assert base64.b64decode(data.split(",", 1)[1]) == b"<script>alert(1)</script>"
    assert f["字段_格式_非法_无scheme"]["expected"] == "error"
    assert f["字段_格式_合法_百分号编码"]["expected"] == "success"


def test_format_date():
    f = _fmt("date")
    assert f["字段_格式_合法_闰日"]["value"] == "2024-02-29"
    assert f["字段_格式_合法_闰日"]["expected"] == "success"
    assert f["字段_格式_非法_非闰年"]["value"] == "2023-02-29"
    assert f["字段_格式_非法_非闰年"]["expected"] == "error"
    assert f["字段_格式_非法_二月三十"]["expected"] == "error"
    assert f["字段_格式_非法_零日期"]["value"] == "0000-00-00"
    assert f["字段_格式_合法_远边界"]["value"] == "9999-12-31"


def test_format_password():
    f = _fmt("password")
    assert f["字段_格式_弱密码_字典"]["expected"] == "error"
    long_pw = f["字段_格式_超长_hash截断"]["value"]
    assert len(long_pw) == 100
    assert len(long_pw.encode("utf-8")) > 72  # 超过 bcrypt 72 字节截断线
    assert f["字段_格式_unicode密码"]["expected"] == "success"
    assert f["字段_格式_内部空格"]["value"] == "abc DEF 123"


def test_baseline_and_whitespace_additions():
    required = _by_name(build_generic_cases("昵称", is_required=True))
    assert required["昵称_基线_纯数字"] == {
        "case_name": "昵称_基线_纯数字",
        "value": "1234567890",
        "expected": "success",
    }
    assert required["昵称_基线_纯字母"]["value"] == "abcdefghijk"
    assert required["昵称_空白_内部空格"]["value"] == "abc def 你好"
    assert required["昵称_空白_连续空格"]["value"] == "a    b"
    # 混合纯空白 = 空格 + tab + NBSP + 全角空格：必填拦截
    mixed = " " + chr(9) + chr(0xA0) + chr(0x3000)
    assert required["昵称_空白_混合纯空白"]["value"] == mixed
    assert required["昵称_空白_混合纯空白"]["expected"] == "error"
    # 非必填：trim 后视同空
    optional = _by_name(build_generic_cases("昵称", is_required=False))
    assert optional["昵称_空白_混合纯空白"]["expected"] == "normalized"


def test_invisible_additions():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_不可见_软连字符"]["value"] == "test" + chr(0xAD) + "value"
    assert by_name["昵称_不可见_软连字符"]["expected"] == "normalized"
    assert (
        by_name["昵称_不可见_标签字符"]["value"]
        == "abc" + chr(0xE0041) + chr(0xE0042) + "def"
    )
    assert by_name["昵称_不可见_标签字符"]["expected"] == "normalized"
    # 变体选择符是有意义的不可见字符：必须保真而非剥离
    assert by_name["昵称_不可见_变体选择符"]["value"] == chr(0x2764) + chr(0xFE0F)
    assert by_name["昵称_不可见_变体选择符"]["expected"] == "success"
    assert by_name["昵称_不可见_NEL换行"]["value"] == "abc" + chr(0x85) + "def"
    assert by_name["昵称_不可见_NEL换行"]["expected"] == "sanitized"
    assert (
        by_name["昵称_不可见_控制字符"]["value"]
        == "abc" + chr(1) + chr(2) + chr(0x7F) + "def"
    )
    assert by_name["昵称_不可见_控制字符"]["expected"] == "sanitized"


def test_homoglyph_and_multilingual_additions():
    by_name = _by_name(build_generic_cases("昵称"))
    math = by_name["昵称_同形字_数学字母"]
    assert math["value"] == chr(0x1D400) + chr(0x1D401) + chr(0x1D402)
    assert math["expected"] == "normalized"
    assert unicodedata.normalize("NFKC", math["value"]) == "ABC"
    assert by_name["昵称_多语言_土耳其语I"]["value"] == "İstanbul"
    assert by_name["昵称_多语言_德语尖s"]["value"] == "Straße"
    assert by_name["昵称_多语言_德语尖s"]["value"].upper() == "STRASSE"  # 长度 6→7
    arabic_digits = by_name["昵称_多语言_阿拉伯数字"]
    assert arabic_digits["expected"] == "success"  # 真实文字：保真而非归一
    # NFKC 稳定：U+0660 块无兼容性分解，归一化不会破坏用户文字（与数学花体不同）
    assert (
        unicodedata.normalize("NFKC", arabic_digits["value"]) == arabic_digits["value"]
    )
    assert by_name["昵称_多语言_混合方向"]["expected"] == "success"


def test_stress_and_injection_additions():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_压力_嵌套括号"]["value"] == "({[<" * 100 + ">}]})" * 100
    assert by_name["昵称_压力_ReDoS探测"]["value"] == "a" * 50 + "X"
    assert by_name["昵称_压力_ReDoS探测"]["expected"] == "success"
    assert by_name["昵称_命令注入_参数注入"]["value"] == "--force --output=/etc/passwd"
    assert (
        by_name["昵称_XSS绕过_百分号编码"]["value"]
        == "%3Cscript%3Ealert(1)%3C/script%3E"
    )
    assert by_name["昵称_下游_SQL通配符"]["value"] == "100%_宽"
    for name in (
        "昵称_命令注入_参数注入",
        "昵称_XSS绕过_百分号编码",
        "昵称_下游_SQL通配符",
    ):
        assert by_name[name]["expected"] == "sanitized"


def test_fidelity_additions():
    by_name = _by_name(build_generic_cases("昵称"))
    assert by_name["昵称_保真_int32溢出"]["value"] == "2147483648"
    assert by_name["昵称_保真_int64溢出"]["value"] == "9223372036854775808"
    assert by_name["昵称_保真_转义字符"]["value"] == "a\\b\"c'd"
    assert by_name["昵称_保真_长小数"]["value"] == "0.123456789012345678901234567890"
    for name in (
        "昵称_保真_int32溢出",
        "昵称_保真_int64溢出",
        "昵称_保真_转义字符",
        "昵称_保真_长小数",
    ):
        assert by_name[name]["expected"] == "success"


def test_ordinary_positive_baselines():
    by_name = _by_name(
        build_generic_cases("昵称", max_length=20, is_required=True, min_length=4)
    )
    table = {
        "昵称_基线_纯数字": "1234567890",
        "昵称_基线_纯字母": "abcdefghijk",
        "昵称_基线_英文单词": "hello",
        "昵称_基线_大小写混合": "HelloWorld",
        "昵称_基线_字母加数字": "user123",
        "昵称_基线_下划线": "user_name",
        "昵称_基线_连字符": "user-name",
        "昵称_基线_点分隔": "first.last",
        "昵称_基线_数字开头": "2026abc",
        "昵称_基线_中英混合": "Hello你好World",
    }
    for name, val in table.items():
        assert by_name[name]["value"] == val, name
        assert by_name[name]["expected"] == "success", name
    # "张三"仅 2 字符 < min_length=4：长度约束自动翻转为 error
    assert by_name["昵称_基线_中文姓名"]["value"] == "张三"
    assert by_name["昵称_基线_中文姓名"]["expected"] == "error"
    # BVA 中间值: (4+20)//2 = 12
    assert by_name["昵称_边界_中间长度"]["value"] == "a" * 12
    assert by_name["昵称_边界_中间长度"]["expected"] == "success"


def test_middle_length_skipped_when_range_too_small():
    # min=4 max=5: 中点 4 == min，已被"恰好最小长度"覆盖，不重复生成
    cases = build_generic_cases("pin", max_length=5, is_required=True, min_length=4)
    assert "pin_边界_中间长度" not in {c["case_name"] for c in cases}
    # 定长字段 min==max: 中点 == min == max，同样跳过
    fixed = build_generic_cases(
        "手机号", max_length=11, is_required=True, min_length=11
    )
    assert "手机号_边界_中间长度" not in {c["case_name"] for c in fixed}


def test_format_ordinary_positives():
    e, n = _fmt("email"), _fmt("number")
    u, d = _fmt("url"), _fmt("date")
    p, ph = _fmt("password"), _fmt("phone")
    assert e["字段_格式_合法_数字local"]["value"] == "123456789@qq.com"
    assert n["字段_格式_合法_零"]["value"] == "0"
    assert n["字段_格式_合法_前导零小数"]["value"] == "0.5"
    assert u["字段_格式_合法_https简单"]["value"] == "https://example.com"
    assert d["字段_格式_合法_纪元"]["value"] == "1970-01-01"
    assert d["字段_格式_合法_千禧"]["value"] == "2000-01-01"
    assert d["字段_格式_非法_未补零"]["value"] == "2026-1-1"
    assert d["字段_格式_非法_未补零"]["expected"] == "error"
    assert p["字段_格式_合法_常见组合"]["value"] == "Abc12345"
    assert ph["字段_格式_非法_固话"]["value"] == "01012345678"
    assert ph["字段_格式_非法_固话"]["expected"] == "error"
    for c in (
        e["字段_格式_合法_数字local"],
        n["字段_格式_合法_零"],
        n["字段_格式_合法_前导零小数"],
        u["字段_格式_合法_https简单"],
        d["字段_格式_合法_纪元"],
        d["字段_格式_合法_千禧"],
        p["字段_格式_合法_常见组合"],
    ):
        assert c["expected"] == "success"


def test_language_expansion_positives():
    by_name = _by_name(build_generic_cases("昵称"))
    table = {
        "昵称_多语言_日语": "テスト用の日本語です",
        "昵称_多语言_韩语": "안녕하세요",
        "昵称_多语言_俄语": "Привет мир",
        "昵称_多语言_希腊语": "Ελληνικά",
        "昵称_多语言_希腊终sigma": "ΟΔΟΣ",
        "昵称_多语言_印地语": "नमस्ते दुनिया",
        "昵称_多语言_越南语": "Tiếng Việt",
        "昵称_多语言_希伯来语": "שלום עולם",
        "昵称_多语言_繁体中文": "繁體中文測試數據",
        "昵称_多语言_CJK扩展B": "𠮷野家",
    }
    for name, val in table.items():
        assert by_name[name]["value"] == val, name
        assert by_name[name]["expected"] == "success", name
    # CJK 扩展 B：U+20BB7 为 4 字节 UTF-8，整串 3 字 = 10 字节
    cjk_b = by_name["昵称_多语言_CJK扩展B"]["value"]
    assert ord(cjk_b[0]) == 0x20BB7
    assert len(cjk_b.encode("utf-8")) == 10
    # 半角片假名：NFKC → 全角假名
    kana = by_name["昵称_规范化_半角片假名"]
    assert kana["value"] == "ﾃｽﾄｶﾅ"
    assert kana["expected"] == "normalized"
    assert unicodedata.normalize("NFKC", kana["value"]) == "テストカナ"


def test_ligature_explosion_and_context_cases():
    by_name = _by_name(build_generic_cases("昵称"))
    # NFKC 长度爆炸：ﬀ + ﷺ 共 2 码点 → 20 码点，长度校验必须在归一化之后
    lig = by_name["昵称_规范化_连字展开"]
    assert lig["value"] == chr(0xFB00) + chr(0xFDFA)
    assert lig["expected"] == "normalized"
    expanded = unicodedata.normalize("NFKC", lig["value"])
    assert expanded.startswith("ff")
    assert len(expanded) == 20
    # 希腊终位 sigma：lower() 词尾应为 ς(U+03C2) 而非 σ(U+03C3)
    sigma = by_name["昵称_多语言_希腊终sigma"]["value"]
    assert sigma.lower() == "οδο" + chr(0x3C2)
    # 波斯语 ZWNJ：正字法必需字符，NFKC 不剥离，产品也不得剥离（与"不可见_零宽连接符"相对照）
    persian = by_name["昵称_多语言_波斯语ZWNJ"]
    assert persian["value"] == "می" + chr(0x200C) + "شود"
    assert persian["expected"] == "success"
    assert chr(0x200C) in unicodedata.normalize("NFKC", persian["value"])


def test_separator_cases():
    by_name = _by_name(build_generic_cases("昵称"))
    table = {
        "昵称_分隔符_逗号": "苹果,香蕉,,橘子",
        "昵称_分隔符_中文顿号": "苹果、香蕉、橘子",
        "昵称_分隔符_全角逗号": "苹果，香蕉",
        "昵称_分隔符_分号": "a;b;c",
        "昵称_分隔符_冒号": "key:value:extra",
        "昵称_分隔符_竖线": "a|b|c",
        "昵称_分隔符_井号": "标签#话题#锚点",
        "昵称_分隔符_查询串": "a=1&b=2?c#d",
        "昵称_分隔符_百分号陷阱": "50%off%20sale%zz",
        "昵称_分隔符_加号": "C++",
        "昵称_分隔符_斜杠": "选项A/选项B",
        "昵称_分隔符_连字符": "a-b-c",
        "昵称_分隔符_at符号": "a@b@c",
        "昵称_分隔符_脱字符波浪号": "a^b~c",
        "昵称_分隔符_纯分隔符": "#,-|;",
        "昵称_分隔符_引号包裹": '"苹果,香蕉",橘子',
        "昵称_分隔符_转义逗号": "苹果\\,香蕉",
    }
    for name, val in table.items():
        assert by_name[name]["value"] == val, name
        # 全部 success：断言层按"完整往返保真"判定（截断/拆分/解码都算失败）
        assert by_name[name]["expected"] == "success", name
    # 百分号陷阱必须同时含合法编码形态和非法编码形态
    pct = by_name["昵称_分隔符_百分号陷阱"]["value"]
    assert "%20" in pct and "%zz" in pct


def _luhn_valid(num: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(num)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _idcard_checksum_valid(id18: str) -> bool:
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    checks = "10X98765432"
    s = sum(int(c) * w for c, w in zip(id18[:17], weights))
    return checks[s % 11] == id18[17].upper()


def test_format_tags():
    f = _by_name(build_format_cases("字段", "tags"))
    assert f["字段_格式_合法_两标签"]["expected_tags"] == ["苹果", "香蕉"]
    assert f["字段_格式_合法_单标签"]["expected_tags"] == ["苹果"]
    assert f["字段_格式_合法_多标签"]["expected_tags"] == [
        "苹果",
        "香蕉",
        "橘子",
        "葡萄",
    ]
    assert f["字段_格式_空元素"]["expected"] == "normalized"
    assert f["字段_格式_空元素"]["expected_tags"] == ["苹果", "香蕉"]
    assert f["字段_格式_首尾分隔符"]["expected_tags"] == ["苹果"]
    assert f["字段_格式_空格围绕"]["expected_tags"] == ["苹果", "香蕉"]
    assert f["字段_格式_重复标签"]["expected_tags"] == ["苹果", "香蕉"]
    assert f["字段_格式_全角分隔"]["expected_tags"] == ["苹果", "香蕉"]
    assert f["字段_格式_混合分隔"]["expected_tags"] == ["苹果", "香蕉", "橘子"]
    assert "字段_格式_超出标签数" not in f  # 未传 max_tags 不生成
    limited = _by_name(build_format_cases("字段", "tags", max_tags=3))
    over = limited["字段_格式_超出标签数"]
    assert over["value"] == "标签0,标签1,标签2,标签3"
    assert over["expected"] == "error"


def test_format_textarea_time_datetime():
    ta = _fmt("textarea")
    assert ta["字段_格式_合法_多行"]["value"] == "第一行\n第二行\n第三行"
    assert (
        ta["字段_格式_合法_多行"]["expected"] == "success"
    )  # 换行是合法内容，与单行框相反
    assert ta["字段_格式_连续空行"]["expected"] == "success"
    assert ta["字段_格式_CRLF统一"]["expected"] == "normalized"
    t = _fmt("time")
    assert t["字段_格式_非法_时24"]["value"] == "24:00"
    assert t["字段_格式_非法_分60"]["expected"] == "error"
    assert unicodedata.normalize("NFKC", t["字段_格式_全角时间"]["value"]) == "23:59"
    dt = _fmt("datetime")
    assert dt["字段_格式_合法_T分隔"]["value"] == "2026-12-31T23:59"
    assert dt["字段_格式_非法_空格分隔"]["expected"] == "error"
    assert dt["字段_格式_非法_带时区"]["expected"] == "error"


def test_format_idcard():
    f = _fmt("idcard")
    valid = f["字段_格式_合法_18位"]["value"]
    assert valid == "11010519491231002X"
    assert _idcard_checksum_valid(valid), "合法测试号码必须通过 ISO 7064 MOD 11-2 校验"
    bad = f["字段_格式_非法_校验位"]["value"]
    assert not _idcard_checksum_valid(bad), "'校验位错误'用例必须真的校验失败"
    assert len(f["字段_格式_合法_15位旧版"]["value"]) == 15
    assert f["字段_格式_小写x"]["expected"] == "normalized"
    assert f["字段_格式_非法_生日"]["expected"] == "error"


def test_format_bankcard():
    f = _fmt("bankcard")
    assert f["字段_格式_合法_16位"]["value"] == "4111111111111111"
    assert _luhn_valid("4111111111111111")
    v19 = f["字段_格式_合法_19位"]["value"]
    assert len(v19) == 19
    assert _luhn_valid(v19), "19 位测试卡号必须通过 Luhn"
    assert not _luhn_valid(f["字段_格式_非法_Luhn"]["value"]), (
        "Luhn 非法用例必须真的失败"
    )
    assert f["字段_格式_合法_空格分隔"]["expected"] == "normalized"


def test_format_color_plate_ip():
    c = _fmt("color")
    assert c["字段_格式_合法_六位hex"]["value"] == "#FF8800"
    assert c["字段_格式_合法_三位缩写"]["value"] == "#F80"
    assert c["字段_格式_非法_非hex字符"]["expected"] == "error"
    p = _fmt("plate")
    assert p["字段_格式_合法_新能源"]["value"] == "京AD12345"
    assert p["字段_格式_小写"]["expected"] == "normalized"
    assert p["字段_格式_非法_缺省份"]["expected"] == "error"
    ip = _fmt("ip")
    assert ip["字段_格式_非法_段超255"]["value"] == "256.1.1.1"
    assert ip["字段_格式_合法_IPv6压缩"]["value"] == "2001:db8::1"
    assert ip["字段_格式_合法_IPv4映射"]["value"] == "::ffff:192.168.1.1"
    assert ip["字段_格式_非法_前导零"]["expected"] == "error"
    assert ip["字段_格式_非法_双压缩"]["expected"] == "error"
    assert ip["字段_格式_IPv6大写"]["expected"] == "normalized"


def test_phone_non_one_prefix_family():
    f = _fmt("phone")
    assert f["字段_格式_非法_非1开头"]["value"] == "20000000000"
    assert f["字段_格式_非法_非1开头"]["expected"] == "error"
    assert f["字段_格式_非法_国际非86"]["value"] == "+14155552671"
    assert f["字段_格式_00前缀"]["value"] == "008613800138000"
    assert f["字段_格式_00前缀"]["expected"] == "normalized"
    assert f["字段_格式_非法_400号码"]["value"] == "4001234567"
    assert f["字段_格式_非法_短号"]["value"] == "95588"
    for name in (
        "字段_格式_非法_国际非86",
        "字段_格式_非法_400号码",
        "字段_格式_非法_短号",
    ):
        assert f[name]["expected"] == "error"


def test_structured_string_cases():
    by_name = _by_name(build_generic_cases("昵称"))
    # 合法 JSON 形态：确实可解析（但产品必须把它当纯字符串存储）
    assert jsonlib.loads(by_name["昵称_结构_JSON对象"]["value"]) == {
        "name": "测试",
        "age": 18,
    }
    assert jsonlib.loads(by_name["昵称_结构_JSON数组"]["value"]) == [
        1,
        "two",
        None,
        True,
    ]
    assert jsonlib.loads(by_name["昵称_结构_JSON嵌套"]["value"]) == {
        "a": {"b": [1, {"c": None}]}
    }
    # unicode 转义形态：值里必须是字面 张 文本，被 JSON 解析才变"张三"——二次解码即 bug
    esc = by_name["昵称_结构_JSON转义unicode"]["value"]
    assert "\\u5f20" in esc
    assert jsonlib.loads(esc) == {"name": "张三"}
    assert by_name["昵称_结构_Python字典"]["value"] == "{'key': 'value'}"
    assert by_name["昵称_结构_Python列表"]["value"] == "['a', 'b', 3]"
    assert by_name["昵称_结构_引号包裹字符串"]["value"] == '"just a string"'
    for name in (
        "昵称_结构_JSON对象",
        "昵称_结构_JSON数组",
        "昵称_结构_JSON嵌套",
        "昵称_结构_JSON转义unicode",
        "昵称_结构_Python字典",
        "昵称_结构_Python列表",
        "昵称_结构_引号包裹字符串",
        "昵称_结构_XML片段",
        "昵称_结构_YAML样式",
        "昵称_结构_INI样式",
    ):
        assert by_name[name]["expected"] == "success", name
    # 反序列化注入
    php = by_name["昵称_结构_PHP反序列化"]["value"]
    assert php.startswith('O:8:"stdClass"')
    java = by_name["昵称_结构_Java反序列化"]["value"]
    assert base64.b64decode(java).startswith(b"\xac\xed\x00\x05")  # Java 序列化流魔数
    for name in (
        "昵称_结构_PHP反序列化",
        "昵称_结构_Java反序列化",
        "昵称_结构_XML声明注入",
    ):
        assert by_name[name]["expected"] == "sanitized"


def test_format_json_type():
    f = _fmt("json")
    for name in (
        "字段_格式_合法_对象",
        "字段_格式_合法_数组",
        "字段_格式_合法_嵌套",
        "字段_格式_合法_多行缩进",
    ):
        jsonlib.loads(f[name]["value"])  # 合法用例必须真的是合法 JSON
        assert f[name]["expected"] == "success"
    for name in (
        "字段_格式_非法_单引号",
        "字段_格式_非法_尾逗号",
        "字段_格式_非法_无引号键",
        "字段_格式_非法_截断",
        "字段_格式_非法_纯文本",
    ):
        with pytest.raises(jsonlib.JSONDecodeError):
            jsonlib.loads(f[name]["value"])  # 非法用例必须真的解析失败
        assert f[name]["expected"] == "error"
    deep = f["字段_格式_深度嵌套"]
    assert deep["value"].count('"a":') == 100
    assert deep["expected"] == "error"


def test_format_xml_type():
    f = _fmt("xml")
    for name in (
        "字段_格式_合法_简单",
        "字段_格式_合法_带属性",
        "字段_格式_合法_带声明",
        "字段_格式_合法_CDATA",
    ):
        ET.fromstring(f[name]["value"].encode("utf-8"))  # 合法用例必须真的可解析
        assert f[name]["expected"] == "success"
    for name in (
        "字段_格式_非法_未闭合",
        "字段_格式_非法_标签不匹配",
        "字段_格式_非法_裸文本",
    ):
        with pytest.raises(ET.ParseError):
            ET.fromstring(f[name]["value"].encode("utf-8"))
        assert f[name]["expected"] == "error"
    assert f["字段_格式_危险_XXE外部实体"]["expected"] == "sanitized"
    assert f["字段_格式_危险_十亿笑声"]["expected"] == "sanitized"


def test_generate_all_text_equals_generic():
    all_text = TestCaseFactory.generate_cases(
        "昵称", max_length=20, is_required=True, min_length=4
    )
    generic = build_generic_cases("昵称", max_length=20, is_required=True, min_length=4)
    assert all_text == generic  # 默认 field_type="text" = 通用数据集全量


def test_generate_all_typed_field_recipe():
    cases = TestCaseFactory.generate_cases(
        "注册邮箱", "email", max_length=64, is_required=True
    )
    names = {c["case_name"] for c in cases}
    # 1) 格式等价类全量并入
    fmt_names = {c["case_name"] for c in build_format_cases("注册邮箱", "email")}
    assert fmt_names <= names
    # 2) 空值/空白类并入
    for n in (
        "注册邮箱_空值校验",
        "注册邮箱_纯空格",
        "注册邮箱_空白_NBSP纯",
        "注册邮箱_空白_混合纯空白",
    ):
        assert n in names
    # 3) 注入类（sanitized）全量并入
    generic = build_generic_cases("注册邮箱", max_length=64, is_required=True)
    assert {c["case_name"] for c in generic if c["expected"] == "sanitized"} <= names
    # 4) 与格式语义冲突的 success 类不得并入
    for n in (
        "注册邮箱_中文输入",
        "注册邮箱_保真_int64精度",
        "注册邮箱_分隔符_逗号",
        "注册邮箱_恰好最大长度",
        "注册邮箱_结构_JSON对象",
        "注册邮箱_首尾空格",
    ):
        assert n not in names
    # 命名唯一 + 枚举合法
    assert len(names) == len(cases)
    for c in cases:
        assert c["expected"] in EXPECTED_ENUM


def test_generate_all_textarea_flips_newline():
    cases = TestCaseFactory.generate_cases("个性签名", "textarea", max_length=200)
    by_name = {c["case_name"]: c for c in cases}
    assert by_name["个性签名_换行注入"]["expected"] == "success"  # 已反转
    assert by_name["个性签名_格式_合法_多行"]["expected"] == "success"
    # 其他 sanitized 用例不受影响
    assert by_name["个性签名_XSS脚本注入"]["expected"] == "sanitized"
    # 原始通用数据集不被污染（反转是拷贝，不是原地修改）
    generic = {
        c["case_name"]: c for c in build_generic_cases("个性签名", max_length=200)
    }
    assert generic["个性签名_换行注入"]["expected"] == "sanitized"


def test_generate_all_unknown_type_raises():
    with pytest.raises(ValueError):
        TestCaseFactory.generate_cases("字段", "money")


def test_length_constraint_flips_success_to_error():
    by_name = _by_name(
        build_generic_cases("昵称", max_length=20, is_required=True, min_length=4)
    )
    assert by_name["昵称_基线_中文姓名"]["expected"] == "error"  # "张三" 2 字符 < min 4
    assert by_name["昵称_保真_负零"]["expected"] == "error"  # "-0" 2 字符 < min 4
    assert by_name["昵称_压力_嵌套括号"]["expected"] == "error"  # 900 字符 > max 20
    assert by_name["昵称_保真_超长整数"]["expected"] == "error"  # 32 字符 > max 20
    assert (
        by_name["昵称_基线_英文单词"]["expected"] == "success"
    )  # "hello" 5 字符在 [4,20] 内不翻转
    # 无约束则不翻转
    loose = _by_name(build_generic_cases("昵称"))
    assert loose["昵称_基线_中文姓名"]["expected"] == "success"
    assert loose["昵称_压力_嵌套括号"]["expected"] == "success"
    # 空值语义不受 min_length 影响（trim 后为空 → 由 required 决定，不翻转）
    optional = _by_name(build_generic_cases("备注", is_required=False, min_length=4))
    assert optional["备注_空值合法"]["expected"] == "success"
    assert optional["备注_纯空格"]["expected"] == "success"
    # sanitized / normalized 不参与翻转
    strict = _by_name(build_generic_cases("密码", min_length=20))
    assert (
        strict["密码_命令注入_反引号"]["expected"] == "sanitized"
    )  # 8 字符 < 20 但注入类不翻转
    assert strict["密码_不可见_零宽空格"]["expected"] == "normalized"


def test_generate_all_includes_format_cases():
    """generate_cases 对类型化字段确实合并了格式等价类的全部输出"""
    cases = TestCaseFactory.generate_cases(
        "注册邮箱", "email", max_length=64, is_required=True
    )
    fmt = build_format_cases("注册邮箱", "email")
    names = {c["case_name"] for c in cases}
    assert {c["case_name"] for c in fmt} <= names  # 格式等价类一条不少
    assert len(fmt) == 15
    # 构成: 空白 4 + 格式 15 + 注入 44
    ws = [
        c
        for c in cases
        if c["case_name"].endswith(
            ("空值校验", "空值合法", "纯空格", "空白_NBSP纯", "空白_混合纯空白")
        )
    ]
    inj = [c for c in cases if c["expected"] == "sanitized"]
    assert (len(ws), len(fmt), len(inj), len(cases)) == (4, 15, 44, 63)


def test_full_catalog_mode():
    catalog = TestCaseFactory.generate_cases("字段", "all", max_tags=5)
    names = [c["case_name"] for c in catalog]
    # 平铺合并后 case_name 全局唯一（类型前缀防撞名）
    assert len(names) == len(set(names)), "目录存在 case_name 撞名"
    # 1) 通用集全量在内
    generic = build_generic_cases("字段")
    assert {c["case_name"] for c in generic} <= set(names)
    # 2) 每种类型的格式等价类都在内
    fmt_total = 0
    for t in TestCaseFactory.FIELD_TYPES:
        fmt = build_format_cases(f"字段_{t}", t, max_tags=5)
        assert {c["case_name"] for c in fmt} <= set(names), t
        fmt_total += len(fmt)
    # 3) 总数 = 通用 + 全部格式，一条不多一条不少
    assert len(catalog) == len(generic) + fmt_total
    # 4) 结构与枚举合法
    for c in catalog:
        assert (
            {"case_name", "value", "expected"}
            <= set(c.keys())
            <= {"case_name", "value", "expected", "expected_tags"}
        )
        assert c["expected"] in EXPECTED_ENUM
    # 撞名防护的确证：跨类型同名单用例带类型前缀后并存
    assert "字段_phone_格式_全角数字" in names
    assert "字段_number_格式_全角数字" in names


def test_field_types_constant_in_sync_with_error():
    with pytest.raises(ValueError) as ei:
        build_format_cases("字段", "money")
    for t in TestCaseFactory.FIELD_TYPES:
        assert t in str(ei.value)  # 报错信息必须列出全部类型（常量驱动，防漂移）


def test_package_single_entry():
    """包级单一入口与模块级导入必须指向同一个类"""
    from uitestcenter.TestCaseFactory import TestCaseFactory as PackageEntry

    assert PackageEntry is TestCaseFactory
    # 内部模块不泄漏为入口契约的一部分（下划线约定 + __all__ 只含门面）
    import uitestcenter.TestCaseFactory as pkg

    assert pkg.__all__ == ["TestCaseFactory"]
