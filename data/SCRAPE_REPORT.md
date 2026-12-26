# SIS 2026-27 Term 2 课程数据抓取报告

- **学期**：2026-27 Term 2（strm `2620`）
- **数据源**：sis.cuhk.edu.cn Class Search（只读；connector `cuhksz-cli` 的 `sis` 后端）
- **生成时间**：2026-11-23
- **输出**：`data/courses.json`（`term` / `count` / `courses` / `subjects`）

> **当前快照（2026-12-26 最终）**：913 门课 / 2057 个 section（2054 open + 3 个 AIE190x closed）/ 76 个 subject，913 / 913 门课带有 Class Detail。§1–§9 保留 2026-11-23 首次抓取的历史记录，§10 为 2026-12-23 预刷新，当前数据与 Class Detail 以 §11 为准。

## 1. 总量

| 指标 | 数值 |
|---|---:|
| 课程数（`count`，去重后的课程号） | **498** |
| section 数（class 行，4 位 class number） | **1574** |
| 覆盖 subject 数 | **53 / 115** |
| 空 subject（SIS 返回 0 门 open 课） | 62 |
| 失败 subject | **0** |
| 分桶不可达桶（unreachable） | **0** |
| 重复 class number | **0** |
| 带上课时间的 section | 1524 / 1574（其余为 RSC/THE/PRA 等无固定时间） |

section 类型分布：LEC 824 · TUT 664 · SUP 29 · LAB 23 · PRA 15 · RSC 14 · IND 3 · EXM 1 · THE 1。

> 注：任务描述里的「116 个 subject」与页面下拉不一致——实测下拉选项为 **115 个**（全部为纯字母代码，无被 `isalpha()` 过滤掉的项），本报告以 115 为准。

## 2. 关于验收标准「count > 1000」

**该项未达成，且已确认不是分桶漏课。** 证据链：

1. `count` 统计的是**去重课程号**（与旧 `data/courses.json` 的 `count=98` 口径一致）。本轮 498 个课程号对应 1574 个 class（section）。若按 SIS 的「50 classes」口径（class = 课程-分节行），总量是 **1574 > 1000**。
2. `open_only` 只能传 `True`：把隐藏字段 `SSR_CLSRCH_WRK_SSR_OPEN_ONLY$chk$3` 改成 `N`（或去掉复选框）时，SIS 会直接退回 `SSR_CLSRCH_ENTRY` 入口页、不返回结果——与任务里「open_only=False 返回空」的实测一致。因此本抓取只能拿到 **当前 open 的班级**。
3. 62 个空 subject 是 SIS 的真实返回（subject-only 查询 0 门、无 notice）。其中 **24 个在 2026-27 Term 1 有课**（AIR/AIS/BSC/CBH/CIE/EPB/FEX/GEW/GGE/IBA/ICS/LAW/LIN/LSC/MBI/MBM/MCE/MDS/MES/MFE/MFM/PUB/SUD/URB），另外 38 个两个学期都没有（多为交换/语言/未开设代码）。说明空列表是**学期开课差异**，不是抓取失败。
4. Term 2 选课预约期为 **2026-11-23 ~ 11-25**（抓取当天开放），课表已发布，open 集合即当前可选集合。
5. 独立完整性验证（见第 4 节）显示所有可验证桶 **missing = 0**，无漏课。

## 3. 各 subject 明细

| Subject | Courses | Sections |
|---|---:|---:|
| MAT | 26 | 159 |
| ENG | 8 | 143 |
| MED | 12 | 73 |
| PHY | 30 | 67 |
| CSC | 17 | 64 |
| MUS | 56 | 63 |
| FIN | 8 | 61 |
| PED | 20 | 60 |
| ECO | 15 | 56 |
| GEC | 20 | 51 |
| ACT | 14 | 48 |
| DDA | 17 | 46 |
| GFH | 1 | 46 |
| GEA | 1 | 43 |
| GFN | 1 | 42 |
| GED | 13 | 39 |
| AIE | 12 | 38 |
| ECE | 12 | 38 |
| GEB | 13 | 37 |
| STA | 11 | 36 |
| CEC | 3 | 30 |
| CHI | 6 | 29 |
| BIO | 17 | 27 |
| MGT | 15 | 23 |
| PSY | 15 | 21 |
| BME | 11 | 18 |
| CHM | 10 | 18 |
| MKT | 11 | 16 |
| MSE | 9 | 15 |
| DAI | 1 | 14 |
| MIS | 3 | 14 |
| TRA | 7 | 13 |
| CLC | 5 | 11 |
| ENB | 10 | 11 |
| ENE | 7 | 11 |
| URM | 11 | 11 |
| BIM | 5 | 9 |
| DMS | 3 | 9 |
| HSS | 5 | 9 |
| PHM | 7 | 9 |
| FMA | 2 | 8 |
| GLB | 7 | 7 |
| ERG | 6 | 6 |
| BMA | 2 | 4 |
| FRN | 1 | 4 |
| JPN | 1 | 4 |
| LIT | 3 | 3 |
| CSS | 1 | 2 |
| DME | 1 | 2 |
| IDE | 2 | 2 |
| KOR | 2 | 2 |
| ITE | 1 | 1 |
| SPN | 1 | 1 |
| **合计** | **498** | **1574** |

## 4. 完整性验证

两类独立校验（脚本 `verify.py` / `verify2.py`）：

**(a) component 并集校验**（对 10 个超限 subject）。每个 class 恰好属于一个 component，所以「逐 component 求和」在不超 50 时就是精确真值：

- CSC 64/64、ECO 56/56、FIN 61/61、GEC 51/51、PHY 67/67 — **完全一致**
- ENG / MAT / MED / MUS / PED 的 LEC 或 TUT 单 component 仍超 50（无法整体校验），但其**可验证 component 全部 missing = 0**

**(b) 逐课程校验**（对上列 day 分桶的 component）。单门课一般 < 50 class，可用 `catalog = <号>` + component 精确取全：

- ENG-LEC 7 门、MAT-TUT 24 门、MED-TUT 8 门、MUS-LEC 51 门、PED-LEC 20 门、PHY-LEC 21 门
- 结果：**missing = 0 / extra = 0**（0 门不一致）
- 唯一不可单独校验的是 ENG 1002（单课 62 个 LEC sections > 50）；其 section 标签连续 L01–L62、class number 1048–1109 连续，可视为完整

**与既有数据的回归**：旧 `data/courses.json` 的 9 个 subject（AIE/ECE/CHI/MGT/BIO/GEA/GED/STA/MKT）在本次结果中合计 **98 门**，与旧文件 `count=98` 完全一致。

**抽查**：MAT 3004（Abstract Algebra I，2 sections）存在；CSC 17 门；MAT 1002 共 50 sections（10 LEC + 40 TUT）；ENG 2002B 21、ENG 2002S 41 sections。

## 5. 空 subject 列表（62）

```
ACM AIR AIS AIT ART BGE BSC CBH CIE CLCC DUM EIE ENL EPB EXFE EXGA EXGB EXGBE
EXGBI EXGC EXGD EXGSCLM EXME EXNE EXSE FEMBA FEX FREN FTE GBI GER GERM GEW GGE
GNB HKSL HST IBA ICS IEG IER JAP KORE LAW LIN LSC MAN MBI MBM MCE MDS MES MFE
MFM PHI PUB RMS SFL SPAN SSE SUD URB
```
其中 24 个在 Term 1 有开课（见第 2 节），38 个两学期均无（`data/empty_subject_t1.json`）。

## 6. 方法与实现要点

`scrape.py` 的 `collect()` 无法直接用于真实超限 subject：`[0,0]` 会无限递归（`catalog >= 0` 恒等于全量），且不处理「单门课 > 50 class」。本项目新增（未改动 `connectors/cuhksz-cli`、未动 `index.html`）：

- **`sissearch.py`**：两段式 AJAX Class Search 封装 + Additional Search Criteria（component / units / campus / location / instruct mode / day）+ View All Sections 展开 + 多日时间解析（`TuTh 10:30AM` → 拆成 Tu、Th 两个 meeting，符合 `index.html` 的 `Mo…Su` 单日模型）。
- **`scrape_full.py`**：分桶算法
  1. 先用 `greater than or equal to`(G) / `less than or equal to`(T) 双边数值二分：`G(lo) − G(hi+1)` 或 `T(hi) − T(lo−1)`；
  2. 两端都超限时，按「每班恰取一个值」的维度切分（component → units → campus → location → mode → day），day 最后兜底（跨天重复按 class number 合并）；
  3. 单门课仍超 50（如 MAT 1002、ENG 1002）由维度切分解决；
  4. 只保留的课程行才做 View All Sections 展开（SIS 默认只渲染前 3 节）。

踩到的 SIS 坑（已在代码中处理）：

1. **状态漂移**：做过 View All Sections 后，复用旧的 `win0` 表单快照会让后续查询**静默丢弃 Additional Criteria**。修复：展开后标记 dirty，下一次查询前重新 GET 入口页。
2. **展开时序**：展开用的是「最后一次请求」的 payload/状态；若先查 G(lo) 再查 G(hi+1)，用 G(lo) 的旧状态展开会失败（ENG 2002B/2002S 曾因此少 50 个 section）。修复：先查被排除的边界，再查要保留的边界。
3. `career` 字段只要显式传 `UGCU`/`PGCU` 就返回 0，必须留空（与 connector 注释一致）。
4. `catalog` 的 G/T 是**数值**比较（不是字典序），因此可以用数值区间二分；`contains` 是子串匹配，无法当区间用。

## 7. 复现

```bash
cd /home/april/repo/projects/better-sissearch
/home/april/repo/connectors/cuhksz-cli/.venv/bin/python scrape_full.py            # 全量，逐 subject 缓存到 data/parts/
/home/april/repo/connectors/cuhksz-cli/.venv/bin/python scrape_full.py --only MAT # 单科
/home/april/repo/connectors/cuhksz-cli/.venv/bin/python verify.py                 # component 并集校验
/home/april/repo/connectors/cuhksz-cli/.venv/bin/python verify2.py                # 逐课程校验
```

`data/parts/<SUBJECT>.json` 是逐科原始行缓存（断点续跑）；删除对应文件即可重抓该科。

## 8. 失败清单

无。10 个超限 subject 全部分桶成功，`failures=[]`、`unreachable=[]`。

## 9. SAI 补充：AIE 1902 / AIE 1904（2026-11-27 起）

SIS 快照里 AIE 1902（AI Exploration II）与 AIE 1904（AI Exploration IV）两门**学院专属探索课**的 section 教师全部是 `Staff`，查不到「谁教、哪个主题」。人工智能学院（SAI）官网的课程页公布了 2027 年春季各 section 的具体安排：

- **来源**：<https://sai.cuhk.edu.cn/zh-hans/aie1902-spring2027>、<https://sai.cuhk.edu.cn/zh-hans/aie1904-spring2027>（页面数据由其自带接口 `/zh-hans/api/aie-list?category=217` / `=216` 提供）
- **抓取日**：2026-11-27（1904）、2026-11-28（1902）
- **落盘**：`data/sai_aie1902_spring2027.json`、`data/sai_aie1904_spring2027.json`（SAI 原文 + section 解析字段），由 `apply_sai.py` 叠加进 `data/courses.json`
- **核对**：两门课共 19 个 section 标签 S01–S11 / S01–S08 一一对应；SAI 的教室代码与 SIS 同标签 section 的教室全部一致（1902 的 S07 官网写「授课 TC_311；实验 TC_301」，SIS 记为 TC_301，站点保留 SIS 教室名），可确认映射没有错位

### AIE 1902（11 sections）

| section | 主题 | 教师 | 时间 | 教室（SIS 名） | SAI 地址码 |
|---|---|---|---|---|---|
| S01 | 大语言模型在心理学与心理健康支持中的应用 | 高梦霞 | 周四 15:30–17:30 | Teaching C Bldg 203 | TC_203 |
| S02 | 打造你的第一台 AI 桌面机器人 | 黄旭 | 周二 08:30–10:30 | Teaching Complex C501 | TxC501 |
| S03 | 借助 AI 探索语言模型 | 李肖鹏 | 周一 08:30–10:30 | Teaching Complex C501 | TxC501 |
| S04 | AI 医学影像助手：从病灶识别到报告撰写 | 刘新宇 | 周三 08:30–10:30 | Teaching D Bldg 202 | TD_202 |
| S05 | 人工智能在癌症领域的应用 II | 刘慧 | 周二 08:30–10:30 | Teaching D Bldg 303 | TD_303 |
| S06 | AI 辅助基因组数据分析 | 马文静 | 周五 08:30–10:30 | Teaching A Bldg 313 | TA_313 |
| S07 | 面向具身人工智能的多模态视频理解与人体动作感知 | 彭鲲宇 | 周二 10:30–12:30 | Teaching C Bldg 301 | 授课：TC_311；实验：TC_301 |
| S08 | 多智能体 AI 系统的应用 | George POLYZOS | 周三 13:30–15:30 | Teaching C Bldg 112 | TC_112 |
| S09 | 面向决策的现代人工智能 | 李宇超 | 周二 10:30–12:30 | Teaching A Bldg 314 | TA_314 |
| S10 | AI 生成视频检测：从 AIGC 基础到检测智能体 | 赵望博 | 周二 15:30–17:30 | Teaching D Bldg 211 | TD_211 |
| S11 | AI 决策实验室：打造你的专属智能助手 | 吴澜 | 周五 08:30–10:30 | Teaching C Bldg 109 | TC_109 |

### AIE 1904（8 sections）

| section | 主题 | 教师 | 时间 | 教室（SIS 名） | SAI 地址码 |
|---|---|---|---|---|---|
| S01 | 人工智能与医疗健康应用 | 冯天天 | 周二 08:30–10:30 | Teaching C Bldg 301 | TC_301 |
| S02 | 具身人工智能探索 | 胡君杰 | 周五 10:30–12:30 | Teaching C Bldg 204 | Lecture TC_204; Lab TC_301 |
| S03 | 构建智能多说话人会议转录系统 | 李明 (A) | 周二 08:30–10:30 | Teaching A Bldg 314 | TA_314 |
| S04 | 面向具身人工智能的大语言模型系统 | 凌内文 | 周三 13:30–15:30 | Teaching A Bldg 314 | TA_314 |
| S05 | 医学影像人工智能分析 II | 刘慧 | 周四 08:30–10:30 | Teaching A Bldg 314 | TA_314 |
| S06 | 免疫学中的人工智能：实践入门 | 杨杨 | 周五 08:30–10:30 | Teaching A Bldg 314 | TA_314 |
| S07 | 教会 AI 模型采取行动：数据、训练与评估 | 曾幸山 | 周三 15:30–17:30 | Teaching A Bldg 314 | TA_314 |
| S08 | 香港中文大学（深圳）世界模型探索 | 朱熹 | 周五 10:30–12:30 | Teaching A Bldg 313 | TA_313 |

时间口径：SAI 按 2 小时整块公布（如 08:30–10:30），SIS 课表格位把同一时段渲染到 `:20`（08:30–10:20）。站点以 SAI 公布时间为准，冲突判断因此按完整 2 小时块计。

复现：`python apply_sai.py`（幂等；`--dry-run` 只看变更，自动遍历 `data/sai_aie*_spring2027.json`）。**重跑 `scrape_full.py` 后必须再跑一次**，否则这两门课的教师会回到 `Staff`。

说明：其余 496 门课在 SIS 里本来就显示 `Staff`（教务尚未公布授课教师），站点如实保留，不做猜测；两门学院的探索课因为官网已公布，才做此补充。

---

## 10. 2026-12-23 预刷新与 SIS Class Detail

本节是 25 日最终重抓前的预刷新记录。**这不是最终快照；当前数据见 §11。**

### 10.1 当前 Class Search 快照

- **生成时间 / `snapshot_date`**：2026-12-23
- **学期**：2026-27 Term 2（strm `2620`）
- **数据源**：sis.cuhk.edu.cn Class Search，只读
- **查询 subject**：117 个（`data/subjects.json`）；其中 42 个返回 0 门 open 课，75 个有课
- **失败 / unreachable**：0 / 0
- **重复 class number**：0

| 指标 | 数值 |
|---|---:|
| 课程数（`count`） | **903** |
| section 数（class 行） | **2045（2042 open + 3 AIE190x closed）** |
| 覆盖 subject 数 | **75** |
| 有 Class Detail 的课程 | **903 / 903（100.0%）** |

section 类型分布：LEC 1216 · TUT 668 · THE 36 · LAB 28 · PRA 27 · SEM 26 · SUP 26 · RSC 14 · IND 3 · EXM 1。

AIE1902 / AIE1904 特殊：SIS 当前 open 16 个、closed 3 个（AIE1902 S02、AIE1904 S04、S07）；`scrape_aie_closed.py` 用 all-seats 查询补入 closed 班并写 `"status": "Closed"`，这些班只展示、不可选择、不参与自动组合。

与 2026-11-23 的上一版（498 门课 / 1574 个 section / 53 个 subject）相比，除 AIE190x 的 3 个 closed 参考班外，本轮口径仍为抓取时 open 的班级；本轮快照在 2026-12-23 重新全量抓取。

### 10.2 Class Detail 覆盖与字段

- **来源**：SIS Class Detail，只读；每门课打开一个代表 section 的详情页（优先 LEC，否则第一个 section）。
- **覆盖**：903 / 903 门课（100.0%），失败 0。
- **合并位置**：`data/courses.json` 的每门课新增可选 `detail` 对象；顶层新增 `detail_meta`。
- **缓存**：`data/detail_parts/<SUBJECT>_<CATALOG>.json`，共 903 个解析后的公开字段缓存。**不保存原始 HTML，也不保存含学生姓名的页面。**
- **需求行**：529 门课至少有一条 Enrollment Requirements，共 964 行；分类计数为目标学生 366、先修 258、其它 238、互斥 97、共修 5。分类只是展示辅助，全部原文行都保留。

`detail` 字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `units` | number \| null | Class Detail 显示的课程级学分数 |
| `components` | `[{type,label,required}]` | 组件标签、类型码与是否 required；无法映射类型码时保留 label |
| `required_components` | `[string]` | 必选组件的类型码（仅已映射的类型） |
| `requirements` | `[{kind,text}]` | 逐行保留的选课要求；`kind` 为 `target_students` / `prerequisite` / `corequisite` / `exclusion` / `other` |
| `requirements_text` | string | 原文行按 ` / ` 连接，便于校验没有丢行 |
| `grading` | string \| null | 评分方式（如 Graded、Pass/Fail） |
| `instruction_mode` | string \| null | 授课模式（如 In Person） |
| `medium_of_instruction` | string \| null | 授课语言（Class Attributes） |
| `class_dates` | string \| null | 课程日期，`MM/DD/YYYY - MM/DD/YYYY` |
| `description` | string \| null | 课程简介 |
| `sample_section` | string | 抓取所用的代表 section，如 `L01-LEC(2976)`，仅用于溯源 |
| `source` | string | 固定为 `sis-class-detail` |
| `fetched_at` | string | 详情抓取日期 |
| `notes`（可选） | `[string]` | 该课程的解析备注（如无法映射的组件标签） |

顶层 `detail_meta`：`source`、`fetched_at`、`courses_total`、`courses_with_detail`、`notes`（本轮 28 条）。

**口径要点：** `components`、`required_components` 与 Enrollment Requirements 都是**课程级**信息。SIS 可读页面不提供 section 级 LEC↔TUT 配对，本站不推算、不编造；`sample_section` 也不代表配对关系。教师字段仍以 Class Search 快照为准，Class Detail 中的 Instructor 不用于覆盖它。

### 10.3 抽样

| 课程 | sections | detail 中的关键内容 | 覆盖情况 |
|---|---:|---|---|
| AIE 3007 | 4（LEC+TUT） | 3 units；Lecture + Tutorial 均为 Required；目标学生 `For Y2 SAI students.` + 先修要求 | L01-LEC(2976) |
| MAT 1002 | 50（LEC+TUT） | 3 units；`Students must take MAT1001 or MAT1010 or MAT1011 first.`（prerequisite）；`Students who have taken MAT1012 cannot take this course.`（exclusion） | L01-LEC(1781) |
| BIM 3001 | 3（LEC+TUT） | 目标学生 + P-req + `C-req: ...`（corequisite） | L01-LEC(1994) |
| ACT 8004 | 1（SEM） | 0 units；组件 label 为 `Seminar`，无法映射到类型码，保留 label 并记录 note | S01-SEM(3121) |

### 10.4 已知备注与不一致

`detail_meta.notes` 共 28 条，均如实保留两侧数据、不做修补：

1. **26 门课**的组件 label 是 `Seminar`，没有已知的类型码映射；保留 `Seminar` label（不猜成 `SEM`），因此这些课程的 `required_components` 只列出已映射类型，对应 note 已写入 `detail_meta.notes`。页面展示仍能显示 `Seminar` label。
2. **DDA 6110**：详情要求 TUT，当前 Class Search 只有 LEC（open）。两侧不一致，已记录。
3. **MSE 4020**：detail 抓取自 `L01-LEC(3172)`，快照中同一 section 是 `L01-LEC(2826)`；抓到的是同一课程的代表 section，但 class number 与 15:28 的 Class Search 快照不一致，已记录。25 日最终重抓需一并复核。

### 10.5 验证

2026-12-23 本地验证结果：

- `python3 -m unittest discover -s tests -v`：29 个测试全部通过（解析、代表 section 选择、缓存、离线合并、从当前 payload POST 等）。
- `python3 verify_details.py`：通过（0 error）；覆盖、schema、requirements 原文保留、组件类型、缓存与原始 HTML 检查均通过；仅保留上述 2 条 warning（DDA 6110 与 MSE 4020，另 26 条组件备注已在 `detail_meta.notes` 中）。
- `verify.py`（live 只读，10 个曾需分桶的 subject）：所有 subject `missing = 0`；ENG / MAT / MED / MUS / PED 有一个或多个 component 仍超 50 班，无法得到完整真值，因此该脚本打印的 `MISMATCH`（`extra`）来自不可验证 component，不是漏课。
- `verify2.py`（live 只读，逐课程补验上述不可验证 component）：ENG-LEC 7 门、MAT-TUT 24 门、MED-TUT 8 门、MUS-LEC 63 门、PED-LEC 20 门、PHY-LEC 24 门，`missing = 0`、`extra = 0`、`mismatched courses = 0`；ENG 1002 单课仍超过 50 班，无法单独验证。
- `apply_sai.py --dry-run`：0 个 section 需要更新；AIE1902 / AIE1904 的 19 个 section（16 open + 3 closed）均已叠加 SAI 时间与教师。

### 10.6 25 日最终重抓要做什么（已在 §11 完成）

1. 将 2026-12-23 快照 / 缓存移出工作副本（或删除），用 `scrape_full.py` 全量重抓 Class Search；不要复用 `data/parts` 旧缓存。
2. 运行 `scrape_aie_closed.py`，再重跑 `apply_sai.py`。
3. 重新抓取 Class Detail（`scrape_details.py` 会在 `snapshot_date` 变新后自动拒绝旧日期缓存；可用 `--refresh` 强制重抓），再合并。
4. 运行 `build_ai_data.py`，重建 `data/index.json`、`data/instructors.json` 与 `data/subjects/*.json`。
5. 运行 `verify.py`、`verify2.py`、`verify_details.py` 与全部单元测试；重新检查 MSE 4020 的 class number 不一致。
6. 更新 README / About 弹窗中的快照日期与数字，确认无误后更新线上数据。

---

## 11. 2026-12-26 最终重抓（原定 12-25）

### 11.1 当前 Class Search 快照

- **生成时间 / `snapshot_date`**：2026-12-26
- **学期**：2026-27 Term 2（strm `2620`）
- **数据源**：sis.cuhk.edu.cn Class Search，只读
- **查询 subject**：117 个（`data/subjects.json`）；其中 41 个返回 0 门 open 课，76 个有课
- **失败 / unreachable**：0 / 0；重复 class number：0

| 指标 | 数值 |
|---|---:|
| 课程数（`count`） | **913** |
| section 数（class 行） | **2057（2054 open + 3 AIE190x closed）** |
| 覆盖 subject 数 | **76** |
| 有 Class Detail 的课程 | **913 / 913（100.0%）** |
| SAI 叠加的 AIE1902 / AIE1904 section | **19（16 open + 3 closed）** |

section 类型分布：LEC 1229 · TUT 667 · THE 36 · LAB 28 · PRA 27 · SEM 26 · SUP 26 · RSC 14 · IND 3 · EXM 1。

与 2026-12-23 预刷新（903 / 2045 / 75）相比：课程 +10、section +12、subject +1（新增 FEX，新增 13 门课程、移除 3 门 `FIN 6108` / `GEB 2505` / `GEC 2114`；新增 21 个 class number、移除 9 个）。AIE1902 / AIE1904 的 3 个 closed 班（AIE1902 S02、AIE1904 S04/S07）仍在快照中，只展示、不参与选择与自动组合。

### 11.2 Class Detail 覆盖与字段

- **覆盖**：913 / 913 门课（100.0%），失败 0；缓存 `data/detail_parts/` 共 913 个解析后的公开字段文件。
- **需求行**：528 门课至少有一条 Enrollment Requirements，共 965 行；分类计数为目标学生 368、先修 258、其它 237、互斥 97、共修 5。
- **备注**：`detail_meta.notes` 共 28 条——26 门课组件 label 为 `Seminar`（保留 label，不映射成 `SEM`），以及 `DDA 6110`、`MBI 6011` 详情要求 TUT 但当前 Class Search 只有 LEC。
- **MSE 4020**：12-23 的 class number 不一致已消失——本轮 detail 与快照均为 `L01-LEC(3172)`（旧 `2826` 已不在快照中）。
- **抽样**：AIE 3007（3 units，LEC + TUT 均 Required）、MAT 1002（3 units，先修 + 互斥）、BIM 3001、ACT 8004（0 units，`Seminar` label 备注）与上一版一致。

### 11.3 验证

2026-12-26 本地验证结果：

- `python3 -m unittest discover -s tests -v`：29 个测试全部通过。
- `python3 verify_details.py`：PASS（errors=0，warnings=2：DDA 6110、MBI 6011；其余 28 条备注见 `detail_meta.notes`）。
- `verify.py`（live 只读，10 个曾需分桶的 subject）：所有 subject `missing = 0`；ENG / MAT / MED / MUS / PED 仍有 component 超 50 班，脚本打印的 `MISMATCH`（`extra`）来自不可验证 component，不是漏课。
- `verify2.py`（live 只读，逐课程补验）：ENG-LEC 7 门、MAT-TUT 24 门、MED-TUT 8 门、MUS-LEC 63 门、PED-LEC 20 门、PHY-LEC 24 门，`missing = 0`、`extra = 0`、`mismatched courses = 0`；ENG 1002 单课仍超过 50 班，无法单独验证。
- `apply_sai.py --dry-run`：19 个 section 已叠加后，0 个 section 需要更新。
- `build_ai_data.py`：重建 `data/index.json`（913 门）、`data/instructors.json`（729 位教师）、`data/subjects/*.json`（76 个学科）。

### 11.4 产物

`data/courses.json`（913 门 / 2057 section，含 `detail` 与 `detail_meta`）、`data/detail_parts/`（913）、`data/index.json`、`data/instructors.json`、`data/subjects/*.json`（76）、`data/subjects.json`、`data/failures.json`。README、`llms.txt`、`index.html` 的 About 弹窗已同步到 2026-12-26；旧 2026-12-23 快照与缓存仅备份在工作副本之外，不进入仓库或发布包。
