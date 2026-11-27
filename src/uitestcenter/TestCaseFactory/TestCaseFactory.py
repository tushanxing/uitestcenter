"""单一入口门面：TestCaseFactory。

所有用例数据与生成规则在内部子模块，本文件只保留类门面（唯一公开方法 generate_cases）与合并逻辑：
  _common.py         expected 枚举常量 / FIELD_TYPES / make_adder
  _generic_cases.py  通用数据集 build_generic_cases
  _format_cases.py   格式等价类 build_format_cases
"""

from ._common import FIELD_TYPES
from ._format_cases import build_format_cases
from ._generic_cases import build_generic_cases


class TestCaseFactory:
    """输入框测试用例工厂：告诉它字段规则，自动生成用例数据集。

    每条用例是一个 dict，包含三个字段：
      case_name - 用例名，以字段名为前缀
      value     - 输入值
      expected  - 预期结果，供断言层判定：
          success    合法输入，应提交成功；断言需同时校验回显与输入完全一致（保真）
          error      非法输入，应被校验拦截并提示
          sanitized  注入内容不得生效（脚本不执行 / SQL 不拼接 / 路径不解析 /
                     Excel 不计算公式 / 终端不吃转义码），转义存储或直接拦截均算通过
          normalized 不可见字符应被剥离、全角应转半角、组合字符应 NFC 归一后再存储
                     （默认策略为"入库前归一化"；产品若选择原样存储，改为 success 只断言回显保真）
          truncated  前端应截断到 max_length（若产品对超长的策略是截断而非报错，
                     断言层可将 error 类长度用例按此处理）
      expected_tags - 仅 tags 类型携带：预期的拆分后标签列表（list[str]），断言层逐个标签比对

    注意：value 中的不可见字符一律用 \\u 转义书写，禁止改回字面量——
    编辑器 / 格式化工具 / 复制粘贴都可能静默吞掉它们，且 U+202E 等控制字符
    以字面量存在于源码属于 Trojan Source 风险。
    """

    # 所有支持的字段类型（text 无格式等价类，build_format_cases 对其返回空列表）
    FIELD_TYPES = FIELD_TYPES

    # 唯一公开入口：你只需要告诉它字段规则，它自动帮你生成用例
    @staticmethod
    def generate_cases(
        field_name: str,
        field_type: str = "text",
        max_length: int | None = None,
        is_required: bool = False,
        min_length: int | None = None,
        max_tags: int | None = None,
    ) -> list[dict]:
        """按 field_type 生成测试用例数据集（唯一公开方法）。

        field_type 三种模式：
          "text"（默认）  通用数据集全量（自由文本语义）：基线/边界/编码/不可见/注入/保真等
          "all"           全量目录：通用集 + 全部 17 种类型的格式等价类平铺合并，
                          格式用例 case_name 带类型前缀（如 "字段_email_格式_合法"）防止
                          跨类型撞名（phone/number 都有"格式_全角数字"）——建用例库/评审/导出用
          其他 16 种类型   真实字段自动合并：空值/空白类 + 该类型格式等价类 + 注入类(sanitized)

        参数：
          max_length / min_length / is_required
                            字段规则，驱动通用集的边界与空值用例；固定值 success 用例与
                            min/max 冲突时自动翻转为 error（按 trim 后码点数判定）
          max_tags          仅 tags 类型：标签数量上限，传入才生成"超出标签数"用例

        合并规则（类型化字段）：
          - 注入类（sanitized）与格式无关：被格式校验拒掉或转义存储都满足"不生效"
          - 编码/保真/字素/IME/分隔符/结构化类（success）与格式语义冲突，不合并
            （"中文输入"不是合法邮箱）；长度边界（"a"*N）同理，
            定长字段的长度校验已由格式用例覆盖（如 phone 过长/过短）
          - textarea 特殊：通用"换行注入"自动从 sanitized 反转为 success（换行是合法内容）
          - 构成示例（"email", max_length=64, is_required=True）：
              空白类 4 条 + email 格式等价类 15 条 + 注入类 44 条 = 63 条

        用法：
            cases = TestCaseFactory.generate_cases("昵称")  # 默认 text
            cases = TestCaseFactory.generate_cases("注册邮箱", "email", max_length=64, is_required=True)
            cases = TestCaseFactory.generate_cases("个性签名", "textarea", max_length=200)
            cases = TestCaseFactory.generate_cases("兴趣标签", "tags", max_tags=5)
            catalog = TestCaseFactory.generate_cases("字段", "all", max_tags=5)  # 全量目录

        格式等价类默认假设（均为产品相关，expected 按你们的规则调整）：
          phone    默认仅收大陆手机号 1[3-9]xxxxxxxxx（兼容 +86/0086/连字符）；
                   固话/400/短号/非 86 国际号默认 error，支持它们的产品按行内注释调整
          email    主流严格校验（拒无@/连续点/域名连字符开头），接受 + 别名与 IDN 域名
          number   HTML5 <input type=number> 口径（拒千分位/全角/中文句点）
          date     ISO 8601（YYYY-MM-DD），HTML5 <input type=date> 口径
          url      HTML5 <input type=url> 口径（必须带 scheme）
          password 假设存在弱密码字典 + 复杂度校验；密码框回显为掩码，
                   保真断言应改为"同密码可注册成功/可登录"
          time     24 小时制 HH:MM(:SS)，HTML5 <input type=time> 口径
          datetime HTML5 datetime-local 口径（T 分隔、不含时区）
          tags     默认半/全角逗号、顿号均为分隔符；逐标签 trim、去空、去重；
                   拆分结果由 expected_tags（list[str]）表达，规则不同按产品调整
          textarea 换行是合法内容——通用数据集的"换行注入"对此类型自动反转为 success
          idcard   大陆 18 位（ISO 7064 MOD 11-2 校验位）兼容 15 位旧版；
                   号码为公开测试样例，非真实身份证
          bankcard 13-19 位 + Luhn 校验；空格/连字符先剥离再校验
          color    hex 色值口径（#RGB / #RRGGBB，大小写不敏感）
          plate    大陆车牌（省字+字母+5/6 位），间隔点去除、字母自动大写
          ip       IPv4（拒前导零——八进制歧义是 SSRF 绕过向量）+ IPv6（RFC 5952 规范小写）
          json     字段以 JSON 文档为合法输入（管理后台配置框）；应设嵌套深度上限
          xml      字段以 XML 片段为合法输入；解析必须禁用外部实体（XXE）与实体展开（billion laughs）
        """
        generic = build_generic_cases(field_name, max_length, is_required, min_length)
        if field_type == "text":
            return generic

        if field_type == "all":
            cases = list(generic)
            for t in FIELD_TYPES:
                cases += build_format_cases(f"{field_name}_{t}", t, max_tags)
            return cases

        # 类型化字段：先构造格式等价类（未知 field_type 在此抛 ValueError）
        fmt = build_format_cases(field_name, field_type, max_tags)

        whitespace_suffixes = (
            "空值校验",
            "空值合法",
            "纯空格",
            "空白_NBSP纯",
            "空白_混合纯空白",
        )
        whitespace = [
            c for c in generic if c["case_name"].endswith(whitespace_suffixes)
        ]

        injections = []
        for c in generic:
            if c["expected"] != "sanitized":
                continue
            if field_type == "textarea" and c["case_name"].endswith("换行注入"):
                c = {**c, "expected": "success"}  # textarea：换行是合法内容
            injections.append(c)

        return whitespace + fmt + injections
