"""通用数据集：适用于所有输入框的取值用例（text 语义）。

用例结构 / expected 语义 / 不可见字符转义规则见门面 TestCaseFactory 类 docstring。
"""

from ._common import make_adder


def build_generic_cases(
    field_name: str,
    max_length: int | None = None,
    is_required: bool = False,
    min_length: int | None = None,
) -> list[dict[str, str]]:
    cases: list[dict[str, str]] = []
    raw_add = make_adder(cases, field_name)

    def add(name: str, value: str, expected: str) -> None:
        # 长度约束自适应：固定值用例（如"张三"、嵌套括号）与 min/max 冲突时，
        # success 自动翻转为 error，避免数据集自带错误预期。
        # 按 trim 后长度判定（首尾空白不算内容）；trim 后为空的不翻转
        # （空值语义由 required 决定）；sanitized/normalized 不参与翻转。
        if expected == "success":
            n = len(value.strip())
            if n > 0 and (
                (min_length and n < min_length) or (max_length and n > max_length)
            ):
                expected = "error"
        raw_add(name, value, expected)

    # ========== 空值 / 空白类 ==========
    # 必填字段空值必须拦截；非必填字段空值应合法通过（正向用例）
    if is_required:
        add("空值校验", "", "error")
    else:
        add("空值合法", "", "success")

    # 纯空格：trim 后等价于空值，必填校验的高频漏判点
    add("纯空格", "   ", "error" if is_required else "success")

    # 首尾空格：trim 后应保存成功；若与长度约束冲突（trim 前后都无法满足）则跳过
    core = "a" * min_length if min_length and min_length > 3 else "abc"
    padded = f"  {core}  "
    if not max_length or len(padded) <= max_length:
        add("首尾空格", padded, "success")

    # 内部空格：合法（姓名/地址场景），不得拒绝或替换
    add("空白_内部空格", "abc def 你好", "success")
    # 连续空格：内部连续空格不得被静默折叠成一个
    add("空白_连续空格", "a    b", "success")
    # 混合纯空白（空格+tab+NBSP+全角空格）：trim 后应视同空，必填必须拦截
    add("空白_混合纯空白", " \t\u00a0\u3000", "error" if is_required else "normalized")

    # ========== 边界类（边界值法：临界点两侧都要测） ==========
    if max_length:
        # max-1：与 min_length 冲突时跳过（如定长字段），由"低于最小长度"覆盖
        if max_length >= 2 and not (min_length and max_length - 1 < min_length):
            add("最大长度减一", "a" * (max_length - 1), "success")
        add("恰好最大长度", "a" * max_length, "success")
        add("超出最大长度", "a" * (max_length + 1), "error")

    if min_length and min_length >= 2:
        add("低于最小长度", "a" * (min_length - 1), "error")
        add("恰好最小长度", "a" * min_length, "success")
    else:
        # 单字符：最短合法输入（min_length >= 2 时已被"低于最小长度"覆盖）
        add("单字符", "a", "success")

    # BVA 中间值：标准边界值分析五点位（min-1/min/中间/max/max+1）的中段
    if (
        min_length
        and max_length
        and min_length < (min_length + max_length) // 2 < max_length
    ):
        add("边界_中间长度", "a" * ((min_length + max_length) // 2), "success")

    # 超长压力：验证前端不卡死、后端拒绝；无长度限制时应能正常保存
    add(
        "万字符压力",
        "a" * 10000,
        "error" if max_length and max_length < 10000 else "success",
    )

    # 嵌套括号：解析器栈 / 括号配对压力
    add("压力_嵌套括号", "({[<" * 100 + ">}]})" * 100, "success")
    # ReDoS 探测：校验正则若含嵌套量词，此值触发灾难性回溯（表现为请求超时）；断言层应设超时阈值
    add("压力_ReDoS探测", "a" * 50 + "X", "success")

    # ========== 编码类（按字符数还是字节数计数的高频 bug） ==========
    # ========== 基线正例（最普通的日常输入；这些挂了说明校验过严或编码坏了） ==========
    add("基线_纯数字", "1234567890", "success")
    add("基线_纯字母", "abcdefghijk", "success")
    add("基线_英文单词", "hello", "success")
    add("基线_大小写混合", "HelloWorld", "success")
    add("基线_字母加数字", "user123", "success")  # 最常见用户名模式
    add("基线_下划线", "user_name", "success")
    add("基线_连字符", "user-name", "success")
    add("基线_点分隔", "first.last", "success")
    add("基线_数字开头", "2026abc", "success")  # 数字开头常被校验器误拒
    add("基线_中文姓名", "张三", "success")  # 中文产品最常见真实输入
    add("基线_中英混合", "Hello你好World", "success")
    add("中文输入", "你好，世界！测试用例", "success")
    add("中英数混合", "abc测试123!@#", "success")
    add("emoji输入", "😀🎉👍💯", "success")
    add(
        "多语言_阿拉伯语", "مرحبا بالعالم", "success"
    )  # 合法 RTL 文字：渲染方向/存储/与标点混排不乱
    add("多语言_泰语", "สวัสดีครับ", "success")  # 无空格分词、堆叠元音符号
    add(
        "多语言_土耳其语I", "İstanbul", "success"
    )  # 大小写转换必须按 Unicode 规则而非系统 locale（土耳其 i/İ 陷阱）
    add(
        "多语言_德语尖s", "Straße", "success"
    )  # upper() 变 "STRASSE" 长度 6→7：大小写转换不得破坏长度约束
    add(
        "多语言_阿拉伯数字", "١٢٣٤٥", "success"
    )  # Arabic-Indic 数字是合法文字应原样保真；实测 NFKC 不折叠它们（与全角/数学花体不同），归一化处理也安全
    add("多语言_混合方向", "abcمرحبا123", "success")  # LTR+RTL 混排：渲染方向不得错乱
    add("多语言_日语", "テスト用の日本語です", "success")  # 假名+汉字混排
    add(
        "多语言_韩语", "안녕하세요", "success"
    )  # 预组合谚文音节（与"规范化_谚文Jamo"相对照）
    add(
        "多语言_俄语", "Привет мир", "success"
    )  # 西里尔正常正例（与"同形字_西里尔a"攻击用例相对照）
    add("多语言_希腊语", "Ελληνικά", "success")  # 希腊字母+重音
    add(
        "多语言_希腊终sigma", "ΟΔΟΣ", "success"
    )  # 上下文相关大小写：lower() 词尾应输出 ς(U+03C2) 而非 σ，转换引擎常做错
    add(
        "多语言_印地语", "नमस्ते दुनिया", "success"
    )  # 连字辅音+元音符号：字素簇数远小于码点数
    add(
        "多语言_越南语", "Tiếng Việt", "success"
    )  # 多层声调符号：NFC/NFD 差异是账号查重/查找失败的经典来源
    add(
        "多语言_希伯来语", "שלום עולם", "success"
    )  # RTL 第二代表（bidi 类别与阿拉伯语不同）
    add(
        "多语言_繁体中文", "繁體中文測試數據", "success"
    )  # 繁体字符集：字体回退与 Big5 历史编码转换
    add(
        "多语言_CJK扩展B", "𠮷野家", "success"
    )  # U+20BB7 为 4 字节 UTF-8：人名常用字，炸 utf8(3字节) 老库表
    add(
        "多语言_波斯语ZWNJ", "می\u200cشود", "success"
    )  # ZWNJ(U+200C) 是波斯语正字法必需字符：不得无差别剥离，应保真
    if max_length:
        # 临界长度按字符（码点）计数：中文 UTF-8 占 3 字节、emoji 占 4 字节，
        # 前后端若按字节计数，这组用例会直接暴露
        add("中文恰好最大长度", "测" * max_length, "success")
        add("中文超出最大长度", "测" * (max_length + 1), "error")
        # 注意：若产品按 UTF-16 计数（1 个 emoji 算 2 字符），此条预期需按产品定义调整
        add("emoji恰好最大长度", "😀" * max_length, "success")
        add(
            "emoji超出最大长度", "😀" * (max_length + 1), "error"
        )  # 若截断，不得切在码点中间产生乱码

    # ========== 特殊字符类 ==========
    add("特殊符号", "~!@#$%^&*()_+-=[]{}\\|;':\",./<>?", "success")

    # ========== 分隔符/拆分类（expected 均为 success：断言点=完整往返保真，不得被截断/拆分/解码） ==========
    # 值流经 join/split 管道（CSV、标签框、配置串、复合键、URL）时，这些字符是撞车点
    add("分隔符_逗号", "苹果,香蕉,,橘子", "success")  # CSV/列表拆分；连续逗号产生空元素
    add("分隔符_中文顿号", "苹果、香蕉、橘子", "success")  # 中文标签输入的常见分隔符
    add("分隔符_全角逗号", "苹果，香蕉", "success")  # 中文 IME 下按全角逗号拆分的场景
    add("分隔符_分号", "a;b;c", "success")  # Cookie 头/配置文件/CSV 变体
    add("分隔符_冒号", "key:value:extra", "success")  # 键值对解析：多冒号不得只取第一段
    add("分隔符_竖线", "a|b|c", "success")  # 竖线分隔的数据交换格式
    add(
        "分隔符_井号", "标签#话题#锚点", "success"
    )  # 自定义分隔符高频选择；且 # 在 URL/GET 提交中是 fragment 起点，未编码 %23 会被静默截断
    add(
        "分隔符_查询串", "a=1&b=2?c#d", "success"
    )  # & = ? # 全是查询串结构字符：提交后不得被二次解析
    add(
        "分隔符_百分号陷阱", "50%off%20sale%zz", "success"
    )  # %20 被二次解码成空格；%zz 非法编码使 decodeURIComponent 直接抛异常
    add(
        "分隔符_加号", "C++", "success"
    )  # + 在查询串解码成空格："C++" 变 "C  " 是经典 bug
    add("分隔符_斜杠", "选项A/选项B", "success")  # 路径/日期/选项拆分
    add("分隔符_连字符", "a-b-c", "success")  # range/UUID/电话号拆分
    add("分隔符_at符号", "a@b@c", "success")  # 联系人列表按 @ 拆 email
    add(
        "分隔符_脱字符波浪号", "a^b~c", "success"
    )  # ^ 是 Windows cmd 转义符，~ 触发 home 目录展开
    add(
        "分隔符_纯分隔符", "#,-|;", "success"
    )  # 值本身就是分隔符：拆分逻辑不得产出空数组或崩溃
    add(
        "分隔符_引号包裹", '"苹果,香蕉",橘子', "success"
    )  # CSV 引号字段：引号内的逗号不是分隔符
    add(
        "分隔符_转义逗号", "苹果\\,香蕉", "success"
    )  # 反斜杠转义分隔符：拆分应识别转义而非硬切

    # ========== 结构化数据类（值"长得像"结构化数据，但必须全程被当作纯字符串） ==========
    # success 断言 = 原样存储/回显；高频 bug：自动解析、双重转义（" 存成 \"）、JSON unicode 双重解码
    add("结构_JSON对象", '{"name": "测试", "age": 18}', "success")
    add("结构_JSON数组", '[1, "two", null, true]', "success")
    add("结构_JSON嵌套", '{"a": {"b": [1, {"c": null}]}}', "success")
    add(
        "结构_JSON转义unicode", '{"name": "\\u5f20\\u4e09"}', "success"
    )  # 值是字面 张 文本：被二次解码成"张三"即 bug
    add(
        "结构_Python字典", "{'key': 'value'}", "success"
    )  # 单引号 repr：非法 JSON，不得被 literal_eval 类逻辑"修复"解析
    add("结构_Python列表", "['a', 'b', 3]", "success")
    add(
        "结构_引号包裹字符串", '"just a string"', "success"
    )  # JSON 编码后的字符串形态：不得剥引号解包
    add(
        "结构_XML片段", "<user><name>测试</name></user>", "success"
    )  # XML 作为普通数据（与 XXE 攻击用例区分）
    add(
        "结构_YAML样式", "key: value  # comment", "success"
    )  # 键值+注释形态：不得被按配置解析
    add("结构_INI样式", "[section] key=value", "success")
    # 反序列化注入：值不得被任何解析器当作序列化对象消费
    add(
        "结构_PHP反序列化", 'O:8:"stdClass":1:{s:1:"a";s:1:"b";}', "sanitized"
    )  # PHP unserialize 对象注入探针
    add(
        "结构_Java反序列化",
        "rO0ABXNyABFqYXZhLnV0aWwuSGFzaE1hcAUH2sHDFmDRAwACRgAKbG9hZEZhY3RvckkACXRocmVzaG9sZHhwP0AAAAAAAAx3CAAAABAAAAAAeA==",
        "sanitized",
    )  # Java 序列化流（ACED0005 魔数）的 base64
    add(
        "结构_XML声明注入", '<?xml version="1.0" encoding="UTF-8"?><root/>', "sanitized"
    )  # 拼入 XML 上下文时不得作为文档声明生效

    # ========== 安全注入类（只要是输入框，默认全加） ==========
    # expected 统一为 sanitized：断言"注入不生效"，而非断言"必须报错"
    add("XSS脚本注入", "<script>alert(1)</script>", "sanitized")
    add(
        "XSS事件注入", "<img src=x onerror=alert(1)>", "sanitized"
    )  # 绕过只挡 <script> 的过滤
    add("XSS_svg注入", "<svg onload=alert(1)>", "sanitized")
    add("XSS_iframe注入", "<iframe src=javascript:alert(1)></iframe>", "sanitized")
    add(
        "XSS实体绕过", "&lt;script&gt;alert(1)&lt;/script&gt;", "sanitized"
    )  # 回显应为字面文本，不得二次反转义
    add("HTML标签注入", "<b>加粗</b><a href='//evil.com'>链接</a>", "sanitized")
    add("SQL注入_永真式", "' OR '1'='1", "sanitized")
    add("SQL注入_注释截断", "admin'--", "sanitized")
    add("SQL注入_堆叠删表", "1; DROP TABLE users--", "sanitized")
    add(
        "SQL注入_union查询",
        "' UNION SELECT username, password FROM users--",
        "sanitized",
    )
    add("命令注入_管道", "| cat /etc/passwd", "sanitized")
    add("命令注入_分号", "abc; rm -rf /", "sanitized")
    add("命令注入_反引号", "`whoami`", "sanitized")
    add("命令注入_子shell", "$(whoami)", "sanitized")
    add(
        "命令注入_参数注入", "--force --output=/etc/passwd", "sanitized"
    )  # 横杠开头：值被拼进命令行时不得被解析成 flag
    add("路径穿越_unix", "../../../../etc/passwd", "sanitized")
    add("路径穿越_windows", "..\\..\\windows\\system32\\config\\sam", "sanitized")
    add(
        "换行注入", "abc\r\ndef", "sanitized"
    )  # 单行框应去除或拒绝换行；textarea 场景按需调整
    add("空字节截断", "abc\x00def", "sanitized")  # \0 导致后端字符串截断的经典 bug
    add(
        "模板注入", "{{7*7}}${7*7}", "sanitized"
    )  # SSTI/前端插值探测：应原样显示而非 49
    add(
        "XXE实体注入",
        '<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>&e;',
        "sanitized",
    )  # 输入被拼进 XML 时生效
    add(
        "LDAP注入", "*)(uid=*))(|(uid=*", "sanitized"
    )  # LDAP 过滤器逃逸（企业域登录场景）
    add(
        "NoSQL注入", '{"$ne": null}', "sanitized"
    )  # 字符串不得被解析成 Mongo 查询操作符
    add(
        "URL伪协议_javascript", "javascript:alert(1)", "sanitized"
    )  # 任何被渲染成 href 的字段都是存储型 XSS
    add(
        "URL伪协议_data",
        "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
        "sanitized",
    )  # base64 即 <script>alert(1)</script>

    # ---------- 过滤器绕过（测 blocklist 的变异 payload，而非框架默认转义） ----------
    add(
        "XSS绕过_百分号编码", "%3Cscript%3Ealert(1)%3C/script%3E", "sanitized"
    )  # URL 解码后是 <script>：延迟解码场景不得生效
    add("XSS绕过_大小写混合", "<ScRiPt>alert(1)</ScRiPt>", "sanitized")
    add(
        "XSS绕过_嵌套剥离", "<scr<script>ipt>alert(1)</script>", "sanitized"
    )  # 剥离一次内层标签后重组出完整 <script>
    add(
        "XSS绕过_ontoggle事件", "<details open ontoggle=alert(1)>", "sanitized"
    )  # 事件名 blocklist 常漏 ontoggle
    add(
        "XSS绕过_href实体编码",
        '<a href="java&#106;avascript:alert(1)">点我</a>',
        "sanitized",
    )
    add(
        "XSS绕过_mXSS变异",
        '<noscript><p title="</noscript><img src=x onerror=alert(1)>">',
        "sanitized",
    )  # 净化器解析与浏览器重解析结果不一致

    # ========== 下游注入类（数据后续被 Excel/终端/HTML 消费，前端转义管不到） ==========
    add(
        "下游_CSV公式注入", "=cmd|' /C calc'!A0", "sanitized"
    )  # 管理后台导出 Excel 那一刻生效
    add("下游_CSV加号公式", "+1+1", "sanitized")
    add("下游_CSV_at公式", "@SUM(A1:A9)", "sanitized")
    add("下游_ANSI转义", "\x1b[31mHACKED\x1b[0m", "sanitized")  # 污染终端日志 / CI 输出
    add(
        "下游_script闭合", "</script>", "sanitized"
    )  # 打断内嵌 HTML 的 JSON（<script>var x=... 场景逃逸）
    add(
        "下游_SQL通配符", "100%_宽", "sanitized"
    )  # 搜索框场景：% 和 _ 不得作为 LIKE 通配符生效

    # ========== 不可见字符 / 规范化类（框架默认防护不覆盖，命中率最高） ==========
    add(
        "不可见_零宽空格", "abc\u200bdef", "normalized"
    )  # 唯一性绕过：视觉上与 "abcdef" 完全相同
    add(
        "不可见_零宽连接符", "abc\u200ddef", "normalized"
    )  # 拉丁等上下文的裸 ZWJ 应剥离；但波斯语正字法的 ZWNJ 必须保留（见"多语言_波斯语ZWNJ"），剥离策略须区分上下文
    add("不可见_BOM头", "\ufeffabc", "normalized")  # 从 Word/网页复制粘贴自带
    add(
        "不可见_双向覆盖", "abc\u202edef", "normalized"
    )  # RTL 显示顺序欺骗（Trojan Source 手法）
    add(
        "不可见_行分隔符", "abc\u2028\u2029def", "sanitized"
    )  # U+2028/2029：不得打断 JS/JSON 上下文；单行框应去除
    add(
        "规范化_组合字符", "café", "normalized"
    )  # "cafe\u0301" 的 NFD 形式（e + U+0301），NFC 归一后应与 U+00E9 等价
    add(
        "不可见_制表符", "abc\tdef", "success"
    )  # tab 是合法空白：单行框粘贴只去 \r\n，tab 应保留且保真
    add("规范化_谚文Jamo", "한", "normalized")  # Jamo 序列应 NFC 组合成 "한"(U+D55C)
    add(
        "不可见_软连字符", "test\u00advalue", "normalized"
    )  # U+00AD：不可见的敏感词过滤绕过载体，应剥离
    add(
        "不可见_标签字符", "abc\U000e0041\U000e0042def", "normalized"
    )  # Unicode Tags 块：隐形隐写/隐藏指令走私，应剥离
    # 变体选择符是【有意义】的不可见字符：剥离会改变显示样式（红心 emoji 变文本心形），必须保真——与上面剥离类相反
    add("不可见_变体选择符", "❤\ufe0f", "success")
    add(
        "不可见_NEL换行", "abcdef", "sanitized"
    )  # U+0085：Python splitlines 视为换行，日志/行数错位来源
    add(
        "不可见_控制字符", "abc\x01\x02\x7fdef", "sanitized"
    )  # C0 控制符 + DEL：应去除，不得破坏日志/终端
    # 同形异义字无法自动归一化（NFKC 不会把西里尔字母映射成拉丁字母），
    # 防冒充属于业务层策略；数据集只保证接受它且回显保真、不崩溃
    add("同形字_西里尔a", "\u0430dmin", "success")  # 视觉与拉丁 "admin" 完全相同
    # 数学花体字母（U+1D400 块）：NFKC 折叠为 "ABC"，常被用来绕过敏感词过滤，比对/过滤时应折叠
    add("同形字_数学字母", "\U0001d400\U0001d401\U0001d402", "normalized")
    # 半角片假名：日文旧编码(Shift_JIS)遗留，NFKC → 全角假名 "テストカナ"
    add("规范化_半角片假名", "ﾃｽﾄｶﾅ", "normalized")
    # NFKC 长度爆炸：\ufb00→ff、\ufdfa(U+FDFA) 1 码点分解成 18 码点（两条合计 2 码点 → 20）——
    # 归一化会让字符串变长，长度校验必须放在归一化之后，否则可被绕过
    add("规范化_连字展开", "\ufb00\ufdfa", "normalized")
    # 全角空格 U+3000：中文输入法下按空格就是它；Java 的 trim() 只删 <=U+0020 删不掉
    add("空白_全角空格", "\u3000abc\u3000", "normalized")
    # 纯 NBSP：HTML 原生校验只 strip ASCII 空白，纯 NBSP 不会判空；此处按更严格策略（视同空白）
    add("空白_NBSP纯", "\u00a0\u00a0\u00a0", "error" if is_required else "normalized")
    add(
        "空白_NBSP内嵌", "abc\u00a0def", "success"
    )  # 合法字符（法语排版等），接受且保真

    # ========== IME / 粘贴产物类 ==========
    add(
        "IME_全角字母数字", "ＡＢＣ１２３", "normalized"
    )  # NFKC 应转半角 "ABC123"；产品若选择原样存储改为 success
    add(
        "IME_中文标点", "，。！？；：、＠＃", "success"
    )  # 用户忘切输入法；通用文本字段应接受
    add(
        "粘贴_智能引号", "“quoted‘’”", "success"
    )  # Word/智能输入法产物，不得被静默替换为直引号

    # ========== 字素簇类（用户眼中的"1 个字符"；计数口径默认码点，需产品确认） ==========
    # 家庭 emoji：1 字素 = 7 码点 = 25 字节（ZWJ 序列），截断不得切在码点中间
    add(
        "字素_家庭emoji",
        "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466",
        "success",
    )
    add("字素_国旗emoji", "🇨🇳🇺🇸", "success")  # 1 面国旗 = 2 个区域指示符码点
    add("字素_肤色修饰", "👍🏽🙏🏿", "success")  # emoji + 肤色修饰符 = 2 码点/字
    add(
        "非法_孤立代理项", "\ud800abc", "sanitized"
    )  # 非法 Unicode：应拒绝或替换为 U+FFFD，专炸 JSON 序列化/入库编码

    # ========== 保真类（类型混淆/精度；expected=success 的断言必须校验回显逐字符相等） ==========
    add(
        "保真_int64精度", "9007199254740993", "success"
    )  # 2^53+1：经 JS Number 一过静默变 ...992，订单号/ID 场景必炸
    add(
        "保真_超长整数", "99999999999999999999999999999999", "success"
    )  # 超出 int64/decimal 范围
    add("保真_科学计数法", "1e5", "success")  # 不得被解析存成 100000
    add("保真_十六进制", "0x10", "success")  # 不得被解析成 16
    add("保真_前导零", "007", "success")  # 前导零不得被吃掉
    add("保真_NaN", "NaN", "success")
    add("保真_Infinity", "Infinity", "success")
    add("保真_负零", "-0", "success")
    add(
        "保真_布尔字符串", "false", "success"
    )  # 不得被解析成假值（Python bool("false")==True 是经典坑）
    add("保真_null字符串", "null", "success")  # 不得被解析成空值
    add("保真_undefined字符串", "undefined", "success")
    add("保真_大小写保持", "AbCdEfG", "success")  # 不得被静默转大/小写
    add(
        "保真_int32溢出", "2147483648", "success"
    )  # int32 max+1：下游按整数解析不得溢出回绕
    add("保真_int64溢出", "9223372036854775808", "success")  # int64 max+1
    add(
        "保真_转义字符", "a\\b\"c'd", "success"
    )  # 反斜杠/双引号/单引号混合：JSON 序列化往返不得丢失或加倍
    add(
        "保真_长小数", "0.123456789012345678901234567890", "success"
    )  # 30 位小数：不得被静默四舍五入

    return cases
