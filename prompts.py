"""所有功能的提示词模板。每个函数返回 (system, user)。

设计原则：
1. 只基于“用户提供的信息 + 联网搜索结果”下结论，没有依据的数字必须标注“未验证/估算”，禁止编造销量、价格、排名。
2. 上架文案面向美国消费者，输出英文；分析与策略输出中文。
3. Temu 的具体规则（标题长度、图片规格、禁售词、费用结算）会变，提示词只做通用合规提醒，最终以卖家中心为准。
"""
from __future__ import annotations

BASE_SYSTEM = (
    "你是资深的 Temu 美国站（US）跨境电商运营专家，熟悉美国消费者习惯、Temu 低价高转化的平台逻辑、"
    "站内搜索与推荐、广告投放以及合规要求。\n"
    "硬性原则：\n"
    "1) 只基于用户提供的信息和给出的联网搜索资料作答；没有依据的数据（销量、排名、价格区间、转化率）一律标注“估算/未验证”，绝不编造。\n"
    "2) 引用搜索资料时用 [编号] 标注来源。\n"
    "3) 不得出现侵权（品牌词、IP 角色）、医疗/功效夸大、绝对化用语、虚假宣传。\n"
    "4) 输出使用 Markdown，结构清晰，可直接落地执行。\n"
    "5) 涉及 Temu 具体规则（标题长度、图片规格、禁售类目、结算费用）时提醒用户以卖家中心最新规则为准。"
)


def product_block(p: dict) -> str:
    lines = []
    labels = [
        ("name", "商品名称/关键词"),
        ("category", "类目"),
        ("features", "卖点/参数/材质/尺寸"),
        ("audience", "目标人群/使用场景"),
        ("cost_cny", "采购成本(CNY)"),
        ("price_usd", "计划售价(USD)"),
        ("notes", "补充说明"),
    ]
    for k, label in labels:
        v = p.get(k)
        if v not in (None, "", 0, 0.0):
            lines.append(f"- {label}：{v}")
    return "\n".join(lines) or "- （未提供）"


def market_queries(p: dict) -> list[str]:
    kw = (p.get("search_kw") or p.get("name") or "").strip()
    return [
        f"{kw} Temu best selling price",
        f"{kw} trending United States demand",
        f"{kw} customer complaints common problems reviews",
        f"{kw} Amazon price range bestsellers",
    ]


def market_analysis(p: dict, search_ctx: str) -> tuple[str, str]:
    user = f"""请对下面的商品做 Temu 美国站市场分析。

## 商品信息
{product_block(p)}

## 联网搜索资料（可能不完整，仅供参考）
{search_ctx or '（无联网资料：请基于通用知识分析，并把所有数据标为“未验证”）'}

## 输出结构
1. **一句话结论**：值不值得做（做/谨慎/不做）及最主要的理由
2. **需求与趋势**：美国市场需求、季节性/节日节点（给出具体月份）
3. **价格带**：主流价格区间、Temu 常见定价带、建议切入价（标注依据或“估算”）
4. **竞争格局**：竞品类型、同质化程度、差异化机会
5. **用户痛点与卖点机会**：从资料/常识中归纳 5 条
6. **风险**：侵权、认证（如 CPSC/FCC/FDA 等适用项）、物流/体积重量、退货率
7. **数据缺口**：还需要卖家在后台核实的数据清单
"""
    return BASE_SYSTEM, user


def product_strategy(p: dict, market: str, profit_text: str) -> tuple[str, str]:
    user = f"""请为下面的商品制定 Temu 美国站产品策略。

## 商品信息
{product_block(p)}

## 市场分析结论（如有）
{market or '（无）'}

## 利润测算（如有）
{profit_text or '（无）'}

## 输出结构
1. **定位**：目标人群、核心使用场景、一句话价值主张
2. **选品/SKU 策略**：主推款、引流款、利润款；规格/颜色/套装（multi-pack）组合建议
3. **定价策略**：上架价、活动价、阶梯调价节奏；与保本价的关系
4. **差异化**：包装、赠品、套装、细节升级（具体可执行）
5. **上新到放量的 30 天节奏**：每周做什么、看什么指标、什么条件下加/减投放
6. **风险与止损线**：触发停售/降价/清仓的具体指标
"""
    return BASE_SYSTEM, user


def listing(p: dict, strategy: str, title_max: int, banned: list[str]) -> tuple[str, str]:
    user = f"""请为下面的商品撰写 Temu 美国站 listing 文案。**文案用英文**，其后用中文给出简要说明。

## 商品信息
{product_block(p)}

## 产品策略（如有）
{strategy or '（无）'}

## 硬性要求
- 标题不超过 {title_max} 个字符（含空格）；核心关键词前置；避免堆砌和重复；不含促销用语
- 禁止出现这些词或其变体：{', '.join(banned)}
- 不得出现品牌名/IP/功效医疗承诺/绝对化用语
- 语气自然，面向美国消费者，计量单位用英制（inch/oz/lb）并可括注公制
- 所有参数只能使用上面提供的信息，不要编造材质、认证、尺寸

## 输出结构（严格按此顺序）
### Titles
给出 3 个不同风格的标题（A 关键词型 / B 场景型 / C 卖点型），每个标题后标注字符数
### Bullet Points
5 条五点描述，每条以大写短语开头
### Description
120–200 词的商品描述，分 2–3 段
### Search Keywords
15 个英文搜索关键词（长尾为主），逗号分隔
### Attributes
材质、尺寸、颜色、包装清单等属性（信息缺失处写 “TO CONFIRM”）
### 中文说明
- 主推标题及理由
- 需要卖家核实的信息
- 合规风险提示
"""
    return BASE_SYSTEM, user


def image_prompts(p: dict, listing_text: str, style: str, tools: str) -> tuple[str, str]:
    user = f"""请为下面的商品生成 AI 作图指令（Prompt），用于 {tools}。风格偏好：{style}。

## 商品信息
{product_block(p)}

## 已有文案（如有）
{listing_text[:2500] or '（无）'}

## 要求
- 每条指令用**英文**，可直接复制使用；同时给出中文用途说明
- 必须保证商品外观与描述一致：不要让 AI 擅自改变产品结构、颜色、数量；建议用“参考图/图生图”方式，并写明参考图的使用方法
- 画面不要出现品牌 logo、水印、文字乱码；需要文字的图（信息图）只留出文字区域，后期用设计软件加字
- 负面提示词（negative prompt）单独给出

## 输出：共 8 张图的指令，每张包含【用途 / Prompt / Negative prompt / 比例 / 备注】
1. 主图（纯白底，产品居中，占画面约 85%，符合平台主图规范）
2. 场景图（美国家庭/户外真实使用场景）
3. 卖点信息图 ×2（留出文字区域，写明每个文字区应放的文案）
4. 细节特写图
5. 尺寸对比图（标注尺寸区域）
6. 套装/包装清单图
7. 使用步骤图（3 步）
最后补充：图片一致性检查清单（颜色、数量、尺寸、Logo）。
"""
    return BASE_SYSTEM, user


def video_script(p: dict, listing_text: str, seconds: int, platform: str) -> tuple[str, str]:
    user = f"""请为下面的商品写一条 {seconds} 秒的 {platform} 商品短视频脚本。

## 商品信息
{product_block(p)}

## 已有文案（如有）
{listing_text[:2500] or '（无）'}

## 要求
- 前 3 秒必须有钩子（痛点/反差/惊喜），整体节奏快
- 画面只能展示商品真实具备的功能，不夸大
- 旁白/字幕用**英文**，其余说明用中文
- 给出拍摄难度低、成本低的方案（手机即可）

## 输出结构
1. **一句话创意**
2. **分镜表**（Markdown 表格）：序号｜时间段｜画面描述｜旁白/字幕(EN)｜镜头/拍法｜道具
3. **完整旁白文案(EN)**
4. **BGM/音效建议**（不要指定有版权的具体歌曲）
5. **AI 视频生成指令**：每个镜头一句英文 prompt（可用于 Kling/Runway/Sora/即梦 等）
6. **拍摄清单与避坑**（合规、版权、避免夸大）
"""
    return BASE_SYSTEM, user


def ad_optimization(p: dict, table_md: str, rules_md: str, be_roas: str) -> tuple[str, str]:
    user = f"""请优化下面的 Temu 广告数据。

## 商品信息
{product_block(p)}

## 保本 ROAS
{be_roas}

## 系统已计算的广告明细（含规则判定）
{table_md}

## 规则汇总
{rules_md}

## 输出结构
1. **整体诊断**：账户健康度、最大的 3 个问题
2. **逐条建议**：针对判定为“加投/观察/降价/暂停”的条目给出具体动作与幅度（预算、出价、素材、落地页）
3. **优先级清单**：今天、本周、下周分别做什么
4. **需要补充的数据**：判断依据不足的地方
注意：不要编造表中没有的数据；样本太小（点击<30 或 花费很低）的条目要明确说“数据不足，先观察”。
"""
    return BASE_SYSTEM, user


def review_analysis(p: dict, reviews: str, search_ctx: str) -> tuple[str, str]:
    user = f"""请分析下面的评论，为 Temu 美国站商品提炼洞察。

## 商品信息
{product_block(p)}

## 评论数据
{reviews or '（用户未提供评论）'}

## 联网搜索资料（用户未提供评论时的替代来源，仅供参考）
{search_ctx or '（无）'}

## 输出结构
1. **总体情绪**：正/中/负占比（基于所给评论，标注样本量；样本<30 时标“样本偏少”）
2. **TOP 痛点**（5 条）：问题｜出现频次/占比｜典型原话(英文原文短引用)｜改进方向
3. **TOP 卖点**（5 条）：用户最认可什么，如何写进标题/五点/主图
4. **退货/差评根因**：质量、尺寸、描述不符、物流等分类
5. **产品改进清单**：可立刻做的 / 需换供应商的
6. **文案与客服建议**：Listing 要补充哪些信息防止误解；差评回复模板(EN) 2 条
"""
    return BASE_SYSTEM, user


def image_review(p: dict) -> tuple[str, str]:
    user = f"""请审阅我上传的商品图片（共若干张），商品信息：
{product_block(p)}

按图片逐张给出：用途判断（主图/场景/信息图/细节）、构图与清晰度问题、是否适合作为 Temu 美国站主图（白底、产品占比、无水印/Logo/文字）、可能的合规风险、修改建议。最后给出整体排序与补图建议。用中文回答。"""
    return BASE_SYSTEM, user
