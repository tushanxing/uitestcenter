"""格式等价类：按 field_type（17 种）分派，各分支规则与默认假设见行内注释。

面向用户的文档（组合用法/假设表）见门面 TestCaseFactory.generate_format_cases 的 docstring。
"""

from ._common import FIELD_TYPES, make_adder


def build_format_cases(
    field_name: str,
    field_type: str,
    max_tags: int | None = None,
) -> list[dict]:
    """按 field_type 生成格式等价类（合法值 + 非法值 + 归一化值）"""
    cases: list[dict] = []
    add = make_adder(cases, field_name)

    if field_type == "email":
        add("格式_合法", "user@example.com", "success")
        add(
            "格式_合法_加号别名", "user+tag@example.com", "success"
        )  # Gmail 式别名，历史上常被误拒
        add("格式_合法_子域名", "user@mail.example.co.uk", "success")
        add(
            "格式_合法_IDN域名", "user@例え.テスト", "success"
        )  # 国际化域名（Punycode 转换）
        add(
            "格式_合法_大小写混合", "User@Example.COM", "success"
        )  # 应接受；local part 是否区分大小写由产品定
        add(
            "格式_合法_数字local", "123456789@qq.com", "success"
        )  # 国内最常见邮箱形态（QQ 邮箱）
        add("格式_非法_无at", "user.example.com", "error")
        add("格式_非法_双at", "user@@example.com", "error")
        add("格式_非法_缺域名", "user@", "error")
        add("格式_非法_缺local", "@example.com", "error")
        add("格式_非法_含空格", "user name@example.com", "error")
        add("格式_非法_连续点", "user..name@example.com", "error")
        add("格式_非法_域名连字符开头", "user@-example.com", "error")
        # 全角 IME 产物：NFKC 可转半角字母和 ＠；但 "。"(U+3002) 无 NFKC 映射，需产品自建映射表
        add("格式_全角IME", "ｕｓｅｒ＠ｅｘａｍｐｌｅ。ｃｏｍ", "normalized")
        add(
            "格式_不可见_零宽", "user\u200b@example.com", "normalized"
        )  # 剥离后应变合法；不剥离会误判非法
    elif field_type == "phone":
        add("格式_合法_手机号", "13800138000", "success")
        add("格式_合法_国家码", "+8613800138000", "success")
        add(
            "格式_合法_分隔符", "138-0013-8000", "normalized"
        )  # 存储前去除分隔符；产品不支持分隔符则改 error
        add("格式_非法_过短", "1380013800", "error")  # 10 位
        add("格式_非法_过长", "138001380001", "error")  # 12 位
        add(
            "格式_非法_号段", "12345678901", "error"
        )  # 11 位但非 1[3-9] 号段；只校验长度的产品改 success
        add("格式_非法_含字母", "1380013800a", "error")
        add("格式_非法_中文数字", "一三八零零一三八零零零", "error")  # IME 未切换
        add(
            "格式_非法_误贴邮箱", "13800138000@qq.com", "error"
        )  # 用户把邮箱贴进手机号框
        add(
            "格式_非法_固话", "01012345678", "error"
        )  # 默认口径只收手机号；支持固话的产品改 success
        add(
            "格式_非法_非1开头", "20000000000", "error"
        )  # 11 位但 2 开头；只校验长度不校验号段的产品改 success
        add(
            "格式_非法_国际非86", "+14155552671", "error"
        )  # 美国号码；默认只收 +86，支持国际号的产品改 success
        add(
            "格式_00前缀", "008613800138000", "normalized"
        )  # 00 是国际前缀另一种写法，等价 +86 应识别归一；不支持则改 error
        add("格式_非法_400号码", "4001234567", "error")  # 400/800 客服号非个人手机号
        add("格式_非法_短号", "95588", "error")  # 银行/客服短号（110/12345 等同类）
        add(
            "格式_全角数字", "１３８００１３８０００", "normalized"
        )  # NFKC → 11 位合法手机号
        add("格式_不可见_零宽", "138\u200b00138000", "normalized")
    elif field_type == "number":
        add("格式_合法_整数", "42", "success")
        add("格式_合法_负数", "-42", "success")
        add("格式_合法_小数", "3.14", "success")
        add(
            "格式_合法_科学计数", "1e5", "success"
        )  # type=number 原生支持；断言数值等价（=100000）
        add("格式_合法_零", "0", "success")  # 零常被"非空即真"判断误伤
        add("格式_合法_前导零小数", "0.5", "success")
        add("格式_非法_含字母", "42a", "error")
        add("格式_非法_双小数点", "1.2.3", "error")
        add("格式_非法_双负号", "--42", "error")
        add(
            "格式_非法_千分位", "1,000", "error"
        )  # HTML5 原生拒绝；产品若接受千分位改 normalized
        add("格式_非法_中文句点", "1。5", "error")  # IME 全角句号
        add("格式_全角数字", "１２３", "normalized")  # NFKC → "123"
    elif field_type == "url":
        add("格式_合法_http", "http://example.com", "success")
        add("格式_合法_https简单", "https://example.com", "success")  # 最朴素的日常 URL
        add("格式_合法_https完整", "https://example.com:8443/a/b?c=1#d", "success")
        add("格式_合法_IDN", "https://例え.テスト/路径", "success")
        add(
            "格式_合法_百分号编码",
            "https://example.com/s?q=%E4%B8%AD%E6%96%87",
            "success",
        )
        add(
            "格式_非法_无scheme", "example.com", "error"
        )  # HTML5 type=url 口径；产品若自动补 https 改 normalized
        add("格式_非法_含空格", "http://exa mple.com", "error")
        add(
            "格式_危险_javascript", "javascript:alert(1)", "sanitized"
        )  # 存储型 XSS：被渲染成 href 时爆炸
        add(
            "格式_危险_data",
            "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
            "sanitized",
        )
        add("格式_危险_file", "file:///etc/passwd", "sanitized")
    elif field_type == "date":
        add("格式_合法_ISO", "2026-12-31", "success")
        add("格式_合法_纪元", "1970-01-01", "success")  # Unix epoch：时区转换差一天陷阱
        add("格式_合法_千禧", "2000-01-01", "success")  # Y2K 边界
        add("格式_合法_闰日", "2024-02-29", "success")
        add("格式_合法_远边界", "9999-12-31", "success")
        add("格式_非法_非闰年", "2023-02-29", "error")
        add("格式_非法_二月三十", "2026-02-30", "error")
        add("格式_非法_月份十三", "2026-13-01", "error")
        add(
            "格式_非法_斜杠序", "31/12/2026", "error"
        )  # HTML5 type=date 要求 ISO；产品若支持多格式按需调整
        add(
            "格式_非法_未补零", "2026-1-1", "error"
        )  # HTML5 口径要求补零；宽松解析的产品改 normalized
        add("格式_非法_文字日期", "下周五", "error")
        add("格式_非法_零日期", "0000-00-00", "error")  # MySQL 零日期陷阱
    elif field_type == "password":
        add(
            "格式_弱密码_字典", "password123", "error"
        )  # 假设有弱密码字典校验；没有则删此条
        add("格式_弱密码_纯数字", "12345678", "error")  # 假设有复杂度规则
        add("格式_合法_复杂", "Xk9#mQ2$vL", "success")
        add(
            "格式_合法_常见组合", "Abc12345", "success"
        )  # 用户调研中最常见的"貌似复杂"密码，多数复杂度规则应放行
        add(
            "格式_超长_hash截断", "Aa1!" + "a" * 96, "success"
        )  # 100 字符：bcrypt 只用前 72 字节，断言=不得静默截断
        add(
            "格式_unicode密码", "密码🔒Abc1", "success"
        )  # 应支持非 ASCII；存储前不做 NFC 归一会导致用户无法再次登录
        add("格式_内部空格", "abc DEF 123", "success")  # 内部空格合法，不得 trim
    elif field_type == "time":
        add("格式_合法_时分", "23:59", "success")
        add("格式_合法_带秒", "13:45:30", "success")
        add("格式_合法_午夜", "00:00", "success")
        add("格式_非法_时24", "24:00", "error")
        add("格式_非法_分60", "12:60", "error")
        add(
            "格式_非法_12小时制混用", "13:00 PM", "error"
        )  # 24 小时制口径；12 小时制控件的产品按需调整
        add(
            "格式_非法_未补零", "1:30", "error"
        )  # HTML5 type=time 要求补零；宽松解析的产品改 normalized
        add(
            "格式_全角时间", "２３：５９", "normalized"
        )  # NFKC → "23:59"（全角冒号 U+FF1A 也会折叠）
    elif field_type == "datetime":
        add("格式_合法_T分隔", "2026-12-31T23:59", "success")
        add("格式_合法_带秒", "2026-12-31T23:59:30", "success")
        add(
            "格式_非法_空格分隔", "2026-12-31 23:59", "error"
        )  # HTML5 datetime-local 要求 T；宽松产品改 normalized
        add(
            "格式_非法_带时区", "2026-12-31T23:59:30+08:00", "error"
        )  # datetime-local 口径拒时区；支持时区的产品改 success
        add("格式_非法_缺日期", "23:59", "error")
    elif field_type == "tags":
        # 默认拆分规则：半/全角逗号、顿号均为分隔符；逐标签 trim、去空、去重——产品规则不同时调整 expected_tags
        add("格式_合法_两标签", "苹果,香蕉", "success", ["苹果", "香蕉"])
        add("格式_合法_单标签", "苹果", "success", ["苹果"])
        add(
            "格式_合法_多标签",
            "苹果,香蕉,橘子,葡萄",
            "success",
            ["苹果", "香蕉", "橘子", "葡萄"],
        )
        add(
            "格式_空元素", "苹果,,香蕉", "normalized", ["苹果", "香蕉"]
        )  # 连续分隔符产生空标签，应去除
        add("格式_首尾分隔符", ",苹果,", "normalized", ["苹果"])
        add(
            "格式_空格围绕", "苹果 , 香蕉", "normalized", ["苹果", "香蕉"]
        )  # 逐标签 trim
        add(
            "格式_重复标签", "苹果,苹果,香蕉", "normalized", ["苹果", "香蕉"]
        )  # 默认去重；允许重复的产品改 success 且保留两个
        add(
            "格式_全角分隔", "苹果，香蕉", "normalized", ["苹果", "香蕉"]
        )  # 中文 IME 全角逗号也应识别为分隔符
        add(
            "格式_混合分隔", "苹果,香蕉、橘子", "normalized", ["苹果", "香蕉", "橘子"]
        )  # 逗号+顿号混用
        if max_tags:
            add(
                "格式_超出标签数",
                ",".join(f"标签{i}" for i in range(max_tags + 1)),
                "error",
            )
    elif field_type == "textarea":
        # 注意：textarea 场景下，通用数据集的"换行注入"预期应从 sanitized 反转为 success（换行是合法内容）
        add("格式_合法_多行", "第一行\n第二行\n第三行", "success")
        add("格式_合法_段落列表", "标题\n- 列表项1\n- 列表项2\n结尾", "success")
        add("格式_连续空行", "a\n\n\nb", "success")  # 空行是内容语义，应保留而非压缩
        add("格式_CRLF统一", "a\r\nb", "normalized")  # \r\n 应统一为 \n 存储
        add(
            "格式_末尾换行", "abc\n", "normalized"
        )  # 默认去除尾部换行；产品若保留改 success
    elif field_type == "idcard":
        # 均为公开流传的测试样例号码，非真实身份证
        add(
            "格式_合法_18位", "11010519491231002X", "success"
        )  # 校验位正确；尾号 X 同时测字母校验位
        add(
            "格式_合法_15位旧版", "110105491231002", "success"
        )  # 旧版 15 位；只收 18 位的产品改 error
        add("格式_小写x", "11010519491231002x", "normalized")  # 应接受并归一为大写 X
        add(
            "格式_非法_校验位", "110105194912310021", "error"
        )  # 尾号改 1：ISO 7064 MOD 11-2 校验失败
        add("格式_非法_生日", "110105194912320021", "error")  # 12 月 32 日不存在
        add("格式_非法_含字母", "11010519491231002A", "error")  # 除尾号 X 外不得含字母
        add("格式_非法_过短", "1101051949123100", "error")  # 16 位
    elif field_type == "bankcard":
        add("格式_合法_16位", "4111111111111111", "success")  # 标准测试卡号，Luhn 有效
        add(
            "格式_合法_19位", "6222021234567890128", "success"
        )  # Luhn 有效的 19 位银联风格卡号
        add("格式_合法_空格分隔", "4111 1111 1111 1111", "normalized")  # 剥离空格后校验
        add("格式_合法_连字符分隔", "4111-1111-1111-1111", "normalized")
        add("格式_非法_Luhn", "4111111111111112", "error")  # 尾号改动，Luhn 失败
        add("格式_非法_过短", "411111", "error")
        add("格式_非法_含字母", "4111abcd11111111", "error")
    elif field_type == "color":
        add("格式_合法_六位hex", "#FF8800", "success")
        add("格式_合法_小写hex", "#ff8800", "success")  # 大小写不敏感
        add("格式_合法_三位缩写", "#F80", "success")  # 不支持缩写的产品改 error
        add("格式_非法_无井号", "FF8800", "error")  # 自动补 # 的产品改 normalized
        add("格式_非法_非hex字符", "#GGHHII", "error")
        add("格式_非法_长度错", "#FF880", "error")
        add(
            "格式_非法_css函数", "rgb(255,136,0)", "error"
        )  # hex 输入口径；支持 CSS 颜色的产品改 success
    elif field_type == "plate":
        add("格式_合法_普通", "京A12345", "success")
        add("格式_合法_新能源", "京AD12345", "success")  # 8 位新能源牌照
        add("格式_间隔符", "京A·12345", "normalized")  # 间隔点应剥离
        add("格式_小写", "京a12345", "normalized")  # 应归一为大写
        add("格式_非法_缺省份", "A12345", "error")
        add("格式_非法_纯数字", "1234567", "error")
    elif field_type == "ip":
        add("格式_合法_IPv4", "192.168.1.1", "success")
        add("格式_非法_段超255", "256.1.1.1", "error")
        add("格式_非法_缺段", "192.168.1", "error")
        add("格式_非法_含字母", "192.168.1.a", "error")
        add(
            "格式_非法_前导零", "192.168.001.001", "error"
        )  # 前导零八进制歧义是 SSRF 绕过向量，应拒绝
        add("格式_合法_IPv6回环", "::1", "success")
        add("格式_合法_IPv6完整", "2001:db8:0:0:0:0:0:1", "success")
        add("格式_合法_IPv6压缩", "2001:db8::1", "success")
        add("格式_合法_IPv4映射", "::ffff:192.168.1.1", "success")
        add(
            "格式_IPv6大写", "2001:DB8::1", "normalized"
        )  # hex 大小写不敏感，规范形式小写（RFC 5952）
        add("格式_非法_双压缩", "2001::db8::1", "error")  # 只允许一个 "::"
    elif field_type == "json":
        # 字段以 JSON 文档为合法输入（管理后台配置框场景）
        add("格式_合法_对象", '{"name": "test", "age": 18}', "success")
        add("格式_合法_数组", "[1, 2, 3]", "success")
        add("格式_合法_嵌套", '{"a": {"b": [1, {"c": null}]}}', "success")
        add("格式_合法_多行缩进", '{\n  "key": "value"\n}', "success")
        add(
            "格式_非法_单引号", "{'key': 'value'}", "error"
        )  # Python 字典风格不是合法 JSON
        add("格式_非法_尾逗号", '{"a": 1,}', "error")
        add("格式_非法_无引号键", '{key: "value"}', "error")
        add("格式_非法_截断", '{"a": 1', "error")
        add("格式_非法_纯文本", "hello world", "error")
        add(
            "格式_深度嵌套", '{"a":' * 100 + "1" + "}" * 100, "error"
        )  # 应设深度上限（递归/栈溢出向量）；允许深嵌套的产品改 success
    elif field_type == "xml":
        # 字段以 XML 片段为合法输入；解析侧必须禁用外部实体与实体展开
        add("格式_合法_简单", "<user><name>test</name></user>", "success")
        add("格式_合法_带属性", '<item id="1" type="test">content</item>', "success")
        add(
            "格式_合法_带声明",
            '<?xml version="1.0" encoding="UTF-8"?><root><a>1</a></root>',
            "success",
        )
        add("格式_合法_CDATA", "<data><![CDATA[<not>parsed</not>]]></data>", "success")
        add("格式_非法_未闭合", "<user><name>test", "error")
        add("格式_非法_标签不匹配", "<user></admin>", "error")
        add("格式_非法_裸文本", "hello world", "error")
        add(
            "格式_危险_XXE外部实体",
            '<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>',
            "sanitized",
        )
        # 实体膨胀炸弹（billion laughs 的简化安全版：只展开 27 个节点，不会真的打挂测试环境）
        add(
            "格式_危险_十亿笑声",
            '<!DOCTYPE x [<!ENTITY a "xx"><!ENTITY b "&a;&a;&a;"><!ENTITY c "&b;&b;&b;">]><x>&c;</x>',
            "sanitized",
        )
    elif field_type == "text":
        pass  # 自由文本无格式等价类
    else:
        raise ValueError(
            f"不支持的 field_type: {field_type!r}，可选 {'/'.join(FIELD_TYPES)}；"
            f"另有 'all'=全量目录（由门面 generate_cases 处理）"
        )

    return cases
