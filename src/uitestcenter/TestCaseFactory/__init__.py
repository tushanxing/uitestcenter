"""TestCaseFactory 包 —— 单一入口。

用法（只需要记这一个导入、这一个方法）:
    from uitestcenter.TestCaseFactory import TestCaseFactory

    # 给真实字段生成数据集（按类型自动合并：空白类 + 格式等价类 + 注入类）
    cases = TestCaseFactory.generate_cases("注册邮箱", "email", max_length=64, is_required=True)

    # 自由文本字段（默认 field_type="text"）
    cases = TestCaseFactory.generate_cases("昵称", max_length=20, is_required=True, min_length=4)

    # 全量语料库（通用集 + 全部 17 种类型的格式等价类）：建库/评审/导出
    catalog = TestCaseFactory.generate_cases("字段", "all", max_tags=5)

内部分层（内部实现，请勿直接导入）:
    TestCaseFactory.py   门面类：唯一公开方法 generate_cases
    _common.py           expected 枚举常量 / FIELD_TYPES / make_adder
    _generic_cases.py    通用数据集 build_generic_cases（text 语义）
    _format_cases.py     格式等价类 build_format_cases（17 种 field_type）
"""

from .TestCaseFactory import TestCaseFactory

__all__ = ["TestCaseFactory"]
