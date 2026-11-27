# uitestcenter

UI 自动化测试中心（Python 3.13 · uv · Playwright · pytest · allure）。

当前已实现的核心模块：**TestCaseFactory 输入框测试用例数据集工厂**——告诉它字段规则（类型 / 长度 / 是否必填），一次调用生成带预期结果（expected）的完整用例数据集，供断言层直接消费。

## 快速开始

```bash
uv sync                                    # 安装依赖（首次）
uv run python tests/test.py                # 跑一个示例脚本
uv run pytest tests/ -q                    # 运行测试套件（57 个用例）
```

```python
from uitestcenter.TestCaseFactory import TestCaseFactory

# 自由文本字段（默认 field_type="text"）：通用数据集全量
cases = TestCaseFactory.generate_cases("昵称", max_length=20, is_required=True, min_length=4)

# 类型化字段：空白类 + 该类型格式等价类 + 注入类，自动合并
cases = TestCaseFactory.generate_cases("注册邮箱", "email", max_length=64, is_required=True)

# 全量目录（通用集 + 全部 17 种类型，建库/评审/导出用）
catalog = TestCaseFactory.generate_cases("字段", "all", max_tags=5)
```

配合 pytest 参数化：

```python
@pytest.mark.parametrize("case", cases, ids=lambda c: c["case_name"])
def test_input(page, case):
    page.fill(selector, case["value"])
    match case["expected"]:
        case "success":    ...  # 提交成功且回显逐字符一致
        case "error":      ...  # 校验报错
        case "sanitized":  ...  # 注入不生效
        case "normalized": ...  # 归一化后存储
```

## 核心 API

```python
TestCaseFactory.generate_cases(
    field_name: str,               # 字段名，作为 case_name 前缀（第 1 参不是类型！）
    field_type: str = "text",      # "text" / "all" / 17 种具体类型（见下表）
    max_length: int | None = None, # 最大长度（码点数）
    is_required: bool = False,     # 是否必填
    min_length: int | None = None, # 最小长度
    max_tags: int | None = None,   # 仅 tags 类型：标签数上限，传入才生成超限用例
) -> list[dict]
```

| field_type | 返回内容 |
| --- | --- |
| `"text"`（默认） | 通用数据集全量：无约束 152 条；带典型约束（max=20/min=4/必填）161 条 |
| `"all"` | 全量目录 = 通用集 + 全部 17 种类型的格式等价类（格式用例名带类型前缀防撞名，如 `字段_email_格式_合法`）；约 310 条 |
| 具体类型 | 空白类 4 条 + 该类型格式等价类 + 通用注入类（sanitized）44 条，如 email 共 63 条 |

### 长度约束自适应

固定值的 success 用例与 min/max 冲突时**自动翻转为 error**（按 trim 后码点数判定）：如 `min_length=4` 时 `张三`（2 字符）→ error；`max_length=20` 时嵌套括号压力用例（900 字符）→ error。空值语义（trim 后为空）由 `is_required` 决定，不参与翻转；sanitized/normalized 不翻转。

## 用例结构（断言层契约）

```python
{
    "case_name": "注册邮箱_格式_非法_无at",   # 字段名前缀 + 用例名
    "value": "user.example.com",              # 输入值（一律为 str）
    "expected": "error",                      # 预期结果，断言层按此分发
    "expected_tags": ["苹果", "香蕉"],         # 仅 tags 类型：预期拆分结果
}
```

| expected | 语义 |
| --- | --- |
| `success` | 合法输入，提交成功**且回显与输入逐字符一致**（保真） |
| `error` | 非法输入，应被校验拦截并提示 |
| `sanitized` | 注入内容不得生效（脚本不执行 / SQL 不拼接 / 公式在 Excel 不计算 / 转义码不进终端）；转义存储或直接拦截均算通过 |
| `normalized` | 应归一化后存储（剥离不可见字符 / 全角转半角 / NFC）；产品若选择原样存储，改按 success 断言保真 |
| `truncated` | 预留：前端截断到 max_length（超长策略为截断而非报错的产品使用） |

## 数据集覆盖

**通用数据集**（text 语义，13+ 个类别）：

- 基线正例（纯数字/字母/单词/user123/张三/中英混排…）· 空值与空白（含 NBSP/全角空格/混合纯空白）
- 长度边界（BVA 五点位 + 中间值 + 万字符压力）· 压力（嵌套括号 / ReDoS 探测）
- 编码与多语言（中文/emoji/阿拉伯语 RTL/泰语/印地语/越南语/韩语/繁体/土耳其语/德语 ß/CJK 扩展 B 4 字节人名…）
- 不可见字符与规范化（零宽/BOM/双向覆盖/软连字符/Unicode 标签块/变体选择符/谚文 Jamo/NFKC 连字爆炸…）
- 分隔符（`,、；:|#&=%+/^-~` 及引号包裹/转义形态）· 结构化数据字符串（JSON/dict/list/XML/YAML + PHP/Java 反序列化注入）
- 安全注入（XSS×5 + 绕过×6 / SQL×4 / 命令×4 / 路径穿越 / XXE / LDAP / NoSQL / 伪协议 / CSV 公式 / ANSI…）
- 保真与类型混淆（2^53+1 精度 / int32/int64 溢出 / 1e5 / 0x10 / NaN / "null" / 大小写保持…）
- IME 产物 · 字素簇（家庭 emoji = 7 码点 25 字节 / 孤立代理项）

**格式等价类**（17 种 field_type，默认假设均可按产品调整，见 `generate_cases` docstring）：

| 类型 | 条数 | 要点 |
| --- | --- | --- |
| email | 15 | +别名 / IDN / QQ 数字邮箱 / 7 种非法形态 / 全角 IME / 零宽绕过 |
| phone | 17 | 大陆手机号口径；+86 / 0086 / 分隔符 / 400 / 短号 / 固话 / 非 1 开头 |
| number | 12 | 负数/小数/科学计数/零；千分位、中文句点、双负号拒绝 |
| url | 10 | scheme 必须；`javascript:` / `data:` / `file:` 危险协议 |
| date | 12 | ISO 8601；闰年/二月三十/零日期/1970 纪元/2000 千禧/未补零 |
| time | 8 | 24 小时制；24:00 / 12:60 / 全角时间 |
| datetime | 5 | datetime-local 口径（T 分隔、拒时区） |
| password | 7 | 弱密码字典 / bcrypt 72 字节截断探针 / unicode 密码 / 内部空格 |
| tags | 9(+1) | 拆分结果由 `expected_tags` 表达；去空/去重/全角分隔/超限 |
| textarea | 5 | 换行是合法内容（通用"换行注入"对此类型自动反转为 success） |
| idcard | 7 | ISO 7064 MOD 11-2 校验位正反例（公开测试号码）/ 15 位旧版 / 小写 x |
| bankcard | 7 | Luhn 校验正反例（16/19 位）/ 空格连字符剥离 |
| color | 7 | #RGB / #RRGGBB / 无井号 / 非 hex 字符 |
| plate | 6 | 普通 + 新能源 8 位 / 间隔点剥离 / 小写归一 |
| ip | 11 | IPv4 前导零八进制歧义（SSRF 向量）/ IPv6 压缩 / 双 `::` |
| json | 10 | 合法文档必须真能解析 / 尾逗号、单引号、无引号键拒绝 / 100 层深度嵌套 |
| xml | 9 | XXE 外部实体 / billion laughs 简化安全探针 / CDATA |

全量数据预览：[docs/输入框数据集预览.txt](docs/输入框数据集预览.txt)

## 项目结构

```
src/uitestcenter/TestCaseFactory/
├── __init__.py          # 包入口：from uitestcenter.TestCaseFactory import TestCaseFactory
├── TestCaseFactory.py   # 门面：唯一公开方法 generate_cases + 合并逻辑
├── _common.py           # expected 枚举常量 / FIELD_TYPES / make_adder
├── _generic_cases.py    # 通用数据集 build_generic_cases（内部）
└── _format_cases.py     # 格式等价类 build_format_cases，17 类型分支（内部）
tests/
├── test_testcasefactory.py  # 57 个测试（含解析器/校验算法自校验）
└── test.py                  # 手工调用示例（pytest 不收集此文件名）
docs/
└── 输入框数据集预览.txt       # 全量数据集快照（由 generate_cases("字段","all") 生成）
```

## 开发约定

1. **不可见字符一律用 `\u` 转义书写，禁止字面量**——编辑器/格式化/复制粘贴会静默吞掉它们，且 U+202E 等控制字符以字面量入源码属于 Trojan Source 风险（类 docstring 有完整说明）。
2. **每条用例 = 输入 + 预期**：新增用例必须给出 expected；同一输入值在任一参数组合下不得出现矛盾预期（有专项测试钉住）。
3. **格式用例自校验**：合法用例必须真的能被标准解析器接受（json.loads / ElementTree / Luhn / ISO 7064），非法用例必须真的失败——测试里内置独立实现验证，防止"写错的合法值"。
4. **重构等价性**：涉及生成逻辑的重构，用拆分前后数据集 JSON 快照逐字节比对证明行为不变。
5. 新增 field_type：改 `_common.py` 的 `FIELD_TYPES` + `_format_cases.py` 加分支 + 测试；报错信息自动同步（有测试钉住）。

## Roadmap

- [ ] 断言层：Playwright 驱动 + 按 expected 分发的通用断言（success 需校验回显保真）
- [ ] 交互/状态类数据集（清空重输、粘贴、回车提交、唯一性重复提交等）——独立模块，复用 expected 契约
- [ ] API 层类型混淆数据集（dict/list 直接作为 JSON body 值）
- [ ] 类型化字段的长度边界载体（构造"恰好 max 长度的合法邮箱"）
