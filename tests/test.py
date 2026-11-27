from uitestcenter.TestCaseFactory import TestCaseFactory

# 参数顺序: generate_cases(field_name, field_type, ...)
# 第一个参数是字段名（作为 case_name 前缀），第二个才是类型
cases = TestCaseFactory.generate_cases(
    "注册邮箱", "all", max_length=64, is_required=True
)

print(f"共 {len(cases)} 条")
for c in cases:
    print(f"[{c['expected']:>10}] {c['case_name']:<32} {c['value']!r}")

# 其他常用调用：
# TestCaseFactory.generate_cases("昵称")                          # 自由文本全量（默认 text）
# TestCaseFactory.generate_cases("字段", "all", max_tags=5)       # 全量目录（所有类型）
