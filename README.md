# BetterSISSearch

个人项目 / Personal project

在线体验 / Live demo: https://josh-zhangccc.github.io/better-sissearch/
源码 / Source: https://github.com/Josh-Zhangccc/better-sissearch-source
部署 / Deployment: https://github.com/Josh-Zhangccc/better-sissearch
反馈邮箱 / Contact: 125090969@link.cuhk.edu.cn

---

## 中文

### 一句话

BetterSISSearch 是一个面向 CUHK-SZ 学生的选课排表器。查课、排表、实时对齐冲突，最后给出可以直接在 SIS 里使用的 4 位 class number。

### 为谁解决什么问题

**目标用户**：CUHK-SZ 本科生，尤其是每学期预选、加退选阶段的学生。

**问题**：SIS 的课程检索只能查课，不能模拟一张时间表。学生要在检索结果、课程时间、自己的课表之间来回切换，手动比对冲突，最后还要回到 SIS 输入 class number。检索时每次都要重选年级。流程重复，容易出错。

**做法**：把课表数据一次性抓成静态快照，在浏览器里做可视化排课。选中课程后，课表立刻显示，冲突标红但允许保留。排不顺时可以点「自动组合」，让工具遍历已选课程的 section 找一组互不冲突的安排（可勾「不要早八」）；训练、兼职这类固定安排也能先占住时间，一起参与冲突判断。确认后输出每门 section 的 class number，复制到 SIS 购物车即可。

这里有一个容易被忽略的点。**课程编码**（3 个字母加 4 位数字，如 `MAT 3004`）只是课程标识；SIS 选课真正要输入的是 **class number**（4 位数字，每个 section 一个，如 `1692`）。知道 class number 就能在 SIS 里直接定位课程，省掉一次检索。BetterSISSearch 的价值，就是把“查课、排表、拿 class number”连成一条线。

### 为什么更快：两条流程对比

![传统流程 vs BetterSISSearch](assets/flow-compare.png)

同一个加课目标（示例：MAT 1002，L01 LEC + T01 TUT），两条路径：

| 环节 | 传统 SIS | BetterSISSearch |
|---|---|---|
| 找课 | 选学期（默认停在上一学期）、学科、课程号；超过 50 个班先弹警告 | 一个搜索框，实时筛选 |
| 排时间 | 多个 section 逐条比对 | 选中后直接落到课表 |
| 查冲突 | 对照自己的周课表，人工看重叠 | 冲突实时标红，可在重叠区切换 |
| 输出 | 手动抄 class number | 一键汇总，复制 |
| 耗时 | 约 3–6 分钟/门（实测自动化 2 分 30 秒、8 个页面） | 约 30–60 秒/门（实测 5 个操作 18 秒） |

说明：传统流程中“对照自己的课表”这一步，用的是作者提供的周课表截图（见上图左侧）。SIS 侧为 2026-11-24 实测：登录后从学生中心到加课成功，共 8 个页面，示例课程 MAT 1002。

一位高年级同专业同学的实测：已知要上的课时，**10 分钟**排完（无早八、18 学分、留出周二晚足球训练）；同专业同学用传统方式约 **2 小时**，主要卡在时间查重。

![SIS 实拍：50 个 section 与加课成功](assets/sis-added.png)

![BetterSISSearch 排课界面](assets/bettersis-plan.png)

![确认后给出 class number](assets/bettersis-classnumbers.png)

### 怎么用

1. 打开页面。首次进入按提示选择年级。可以切换中英文和明暗主题。
2. 左侧搜索：课程编码、课名、教师（支持完整姓名和中文名）。筛选：学科、层级、星期、时段、教师；教师筛选面板可按姓名搜索，并按开课数排序。
3. 点击课程，查看它的 section。有 SIS Class Detail 的课程还会显示学分、必选组件、选课要求与课程简介；这些是课程级信息，section 级配对以 SIS 校验为准。实线是已排入课表的 section，虚线是其他可选 section。时间重叠会标红。AIE1902 / AIE1904 额外列出 SIS 当前 closed 的 section（标为 Closed，仅供查看，不能选择，也不参与自动组合）。
4. 在重叠区域重复点击，可以在几个冲突 section 之间循环切换。点击空白处取消选中。
5. 点「自动组合」：工具遍历已选课程的 section，给出一组互不冲突的安排；勾选「不要早八」会排除 09:00 前开始的时间。结果直接落到课表，旁边有「撤销」。
6. 有固定安排（如周二晚足球训练）时，点「我的固定安排 → + 添加」占用一段时间；它会显示在课表里，并参与冲突判断和自动组合。
7. 确认选择。每个 class number 都能单独复制，按 SIS 的顺序逐个粘贴到 Enrollment Shopping Cart 的 Enter Class Nbr；确认弹窗底部可直接跳转到 SIS 或校外 VPN。
8. 教程（含截图）：`tutorial.html`
9. 分享课表：选中课程后，地址栏会自动带上 `?c=...`（class number 连写，例如 `?c=29832844`）；复制地址栏发出，对方打开就能恢复同一张课表。GitHub Pages 上使用 query 链接，不使用 `/29832844/` 这种无文件路径。
10. 想让 AI 帮忙：点右上角「AI 辅助」，里面有给本地 agent 的操作步骤和可复制的示例提示词。
11. 导出课表：课表上方「导出图片」生成当前课表的 PNG（跟随当前明暗主题和语言）；「导出 .ics」生成日历文件，按每周重复，包含已选 section 与固定安排。

无需登录。不写 SIS。不修改任何课程数据。

### 数据与边界

- 数据源：SIS Class Search，2026-27 Term 2（strm 2620）公开课表快照。
- 线上数据：**2026-12-26 最终快照**（2026-27 Term 2）。913 门课，2057 个 section（2054 open + 3 个 AIE190x closed），覆盖 76 个 subject；页面「关于」弹窗已同步到 2026-12-26。上一版（2026-12-23 预刷新）为 903 门课 / 2045 个 section / 75 个 subject；2026-11-23 首版为 498 门课 / 1574 个 section / 53 个 subject。
- Class 详情：2026-12-26 以只读方式读取 SIS Class Detail，913 / 913 门课已合并 `detail` 字段（课程级）：`units`、`components`、`required_components`、`requirements`、`requirements_text`、`grading`、`instruction_mode`、`medium_of_instruction`、`class_dates`、`description`、`sample_section`。详情抓取自该课程的一个代表 section，页面字段按课程级理解。
- 补充：AIE1902 / AIE1904 是学院专属探索课，SIS 中教师显示为 `Staff`；SAI 人工智能学院官方课程页公布的 section 授课时间与教师于 2026-11-27/28 起叠加（`apply_sai.py` + `data/sai_aie*_spring2027.json`，含每个 section 的主题）。SAI 页面共 19 个 section；当前快照包含全部 19 个：16 个 open + 3 个 closed（AIE1902 S02、AIE1904 S04/S07）。closed 班由 `scrape_aie_closed.py` 从 Class Search 的全量结果补入，并标记为 Closed。
- 除 AIE1902 / AIE1904 的 closed 班外，快照只包含抓取时 open 的班级；closed 班仅作参考，不参与选择和自动组合。容量、名额、课程变动以 SIS 为准。
- 运行时不需要 SIS，也不需要登录。全部数据随站点静态分发。
- 已知局限：不提供容量信息；`components` / `required_components` 与 Enrollment Requirements 都是**课程级**，不表示哪个 LEC 与哪个 TUT 绑定。SIS 可读页面不提供 section 级 LEC↔TUT 配对；站点不编造配对，先按类型选 section，组合是否有效以 SIS 校验为准。部分课程有学院/年级限制（如 AIE 探索课），站点不校验选课资格，以 SIS 为准。
- 课程详情字段来自 SIS 页面原文：需求文本按原文保留，分类（目标学生 / 先修 / 共修 / 互斥 / 其它）只是展示辅助。`Seminar` 等无法映射到 section 类型码的组件保留 label 并记录在 `detail_meta.notes`；`DDA 6110` 与 `MBI 6011` 的必选 TUT 在当前 Class Search 中没有 open section，也如实注明。
- 导出：PNG 跟随当前明暗主题和语言；ICS 按课程 Class Detail 的 `class_dates`（缺失时用学期范围）每周重复，不处理节假日、调课与考试，固定安排也会一并导出。
- 分享与 AI：选中的 class number 会连写进 URL 的 `c` 参数；AI / 脚本可直接读 URL，无需下载源码。`c` 里的关闭或不存在 class number 会被跳过并提示，本地已选状态不会被覆盖，直到用户改动。
- AI 数据入口：`llms.txt` 给出数据格式、字段与按需检索方法；`data/index.json` 是紧凑课程索引（约 56 KB）；`data/instructors.json` 是教师 → 课程代码（仅 open 班，约 31 KB）；`data/subjects/<SUBJECT>.json` 是分科完整数据（每个通常 < 90 KB）。完整 `data/courses.json` 约 1.6 MB，不建议一次性加载到模型。

### 隐私

- 不需要账号。不收集姓名、学号、邮箱。
- 选课状态只保存在浏览器本地（localStorage）。
- 如启用匿名访问计数：只记录当日哈希标记，每日加盐，IP 和 User-Agent 不落盘，无法跨日关联，也无法识别个人。
- 访问计数可以在部署时关闭。

### AI 工具与分工

- **AI 工具**：DeepSeek Harness（dsh）Web 对话，模型 `deepseek-flash`；2026-11-23 首版含 1 个数据抓取子代理，2026-12-23 的预刷新与 Class Detail 由本地 agent swarm（抓取 / 前端 / 合并 / 整合验证）完成，2026-12-26 的最终重抓由本地 agent（dsh）完成。
- **浏览器自动化**：ego，用于自测交互与截图（约 128 次截图调用）。
- **人工部分**：需求定义、交互决策、文案审核、数据核验、部署判断。
- **过程明细**：`AI_COLLABORATION_LOG.md`（6 轮迭代 + 补记：11-24、11-28 数据、11-28 功能、12-23 预刷新与 Class Detail、12-26 最终重抓）。

### 用户反馈与改进

**关键发现（2026-11-24 收集，2 位用户）**：一位高年级理工科同学最看重**可视化排表与冲突实时对齐**，class number 只是顺带简化检索；一位低年级心理学同学在简单体验后指出 class number 在 SIS 只能逐条输入，于是把“全部复制”改成逐条复制。

**一位高年级同专业同学（室友）的实测**：他已知自己要上哪些课，约束是“没有早八、18 学分、留出周二晚上的足球训练”。用 BetterSISSearch **10 分钟**排好；同专业同学用传统方式（SIS 检索 + 手工比对）大约花 **2 小时**，主要卡在时间查重，不得不用平板 + 手写笔记录各门课的时间信息来找组合。之后他用 20–30 分钟做学习计划，并用本工具找到了可以加课的时间段。

| 用户 | 使用场景 | 反馈 | 对应的改进 | 证据 |
|---|---|---|---|---|
| U1（高年级理工科，同专业，2026-11-24） | 完整选课流程：18 学分；无早八；留出周二晚足球训练 | 10 分钟排完；同学用 SIS 约 2 小时，卡在时间查重 | 已做：自动组合（可选不要早八）+ 个人固定安排，冲突实时对齐 | 应用内功能；见「怎么用」第 5、6 步与 `AI_COLLABORATION_LOG.md` |
| U2（低年级心理学，2026-11-24） | 简单体验后给出流程建议 | class number 只能逐条输入；“全部复制”用不上，实际是复制一个、去 SIS 粘贴、再下一个 | 已做：每行单独复制 + “复制下一个”进度（0/2 → 2/2），全部复制降为备用 | 截图见 `assets/fig-confirm.png`；线上版已更新 |

**根据反馈计划改进**：

- ✅ 逐条复制 class number：每行独立复制 + “复制下一个”进度，全部复制降为备用（已完成，见 U2）；
- ✅ 自动找“不冲突的 section 组合”，可选“不要早八”（已完成，见 U1）；
- ✅ 支持个人固定安排（如周二晚足球训练），参与冲突判断（已完成，见 U1）；
- 显示空闲时段：评估后暂不做（优先用自动组合解决“找时间加课”，避免界面再堆信息）。

说明：反馈来自本学期选课期的真实使用。不公开用户身份。改进会同步到本仓库的记录与截图。

### 局限与下一步

- 当前线上是 2026-12-26 最终快照（2026-27 Term 2）。下学期复用需要重新抓取。
- 容量信息需要额外数据源，本期不做。
- 课程组件与选课要求是课程级；SIS 不提供 section 级 LEC↔TUT 配对，站点不猜测，最终以 SIS 校验为准。
- 只支持 2026-27 Term 2。下学期复用需要重新抓取。

---

## English

### One line

BetterSISSearch is a course planning simulator for CUHK-SZ students. Search courses, build a timetable, align conflicts in real time, and get the 4-digit class numbers ready for SIS.

### Who it is for and what it solves

**Target users**: CUHK-SZ undergraduates, especially during pre-enrollment and add/drop.

**Problem**: SIS course search finds courses but cannot simulate a timetable. Students switch between search results, meeting times and their own schedule, check conflicts by hand, then type class numbers back into SIS. The search flow also asks for the year every time. It is repetitive and error-prone.

**Approach**: scrape the class schedule once into a static snapshot, then plan visually in the browser. Selected sections appear on the timetable at once. Conflicts are marked red but allowed. When a plan gets stuck, **Auto-combine** searches the selected courses for a clash-free set of sections (with an optional no-morning rule), and personal fixed blocks such as training or a part-time job can hold time and take part in the check. Confirmation outputs each section's class number for the SIS shopping cart.

One point is easy to miss. A **course code** (three letters plus four digits, e.g. `MAT 3004`) is only the catalog identifier. What SIS actually enrolls by is the **class number** (four digits, one per section, e.g. `1692`). With the class number you can locate a course in SIS directly, without searching again. BetterSISSearch connects the three steps: search, plan, and class numbers.

### Why it is faster: two workflows

![Traditional flow vs BetterSISSearch](assets/en/flow-compare-en.png)

Same goal (example: MAT 1002, L01 LEC + T01 TUT), two paths:

| Step | Traditional SIS | BetterSISSearch |
|---|---|---|
| Find the course | Pick term (defaults to the previous term), subject and catalog; a “more than 50 classes” warning appears first | One search box, live filtering |
| Build the week | Compare sections one by one | Selected sections land on the timetable |
| Check conflicts | Compare against your own weekly schedule by hand | Conflicts turn red in real time; click to cycle |
| Get class numbers | Copy them by hand | Collected and copied in one go |
| Time | about 3–6 minutes per course (2 min 30 s automated, 8 pages) | about 30–60 seconds per course (5 actions, 18 seconds measured) |

Note: the “own timetable” step in the traditional flow uses the author's weekly schedule screenshot (left side of the diagram). The SIS side was measured on 2026-11-24: from the student centre to a successful add, 8 pages, with MAT 1002 as the example.

A senior classmate's test: with the courses already known, **10 minutes** to build a timetable (no 8 a.m., 18 credits, Tuesday evening football kept free). Classmates using SIS took about **2 hours**, mostly on conflict checking.

![SIS: 50 sections and a successful add](assets/sis-added.png)

![BetterSISSearch planning view](assets/en/bettersis-plan-en.png)

![Class numbers after confirmation](assets/en/bettersis-classnumbers-en.png)

### How to use

1. Open the page. Pick your year on the first visit. Switch language and theme if needed.
2. Search on the left: course code, title, instructor (full names and Chinese names work). Filter by subject, level, weekday, time and instructor; the instructor panel has its own search box and sorts by course count.
3. Click a course to see its sections. When SIS Class Detail is available, the panel also shows units, required components, enrollment requirements and the description; all of these are course-level, and section pairing is still verified by SIS. Solid blocks are scheduled sections. Dashed blocks are alternatives. Overlaps turn red. AIE1902 / AIE1904 also list sections SIS currently marks closed (shown as Closed, reference only — they cannot be selected or used by Auto-combine).
4. Click an overlapping area again to cycle through conflicting sections. Click empty space to clear the selection.
5. Click **Auto-combine**: it walks the sections of the selected courses and returns a clash-free set; the no-morning option drops anything starting before 09:00. The result lands on the timetable, with an Undo next to it.
6. For a standing commitment (Tuesday football, a part-time job), use **My fixed blocks → + Add**; the block shows on the timetable and takes part in conflict checks and Auto-combine.
7. Confirm. Copy each class number separately, then enter them one by one in the SIS Enrollment Shopping Cart (Enter Class Nbr). The bottom of the confirm dialog has quick links to SIS and the off-campus VPN.
8. Tutorial with screenshots: `tutorial.html`
9. Share a schedule: after selecting sections, the address bar carries `?c=...` (class numbers concatenated, e.g. `?c=29832844`); copy the URL and the same timetable opens for whoever receives it. GitHub Pages uses the query form, not a file-less path like `/29832844/`.
10. Want an AI to help? Click **AI help** in the top right for steps and an example prompt for a local agent.
11. Export the timetable: **Export image** above the timetable saves a PNG in the current theme and language; **Export .ics** creates a calendar file that repeats weekly and includes the selected sections and fixed blocks.

No login. Nothing is written to SIS. No course data is modified.

### Data and boundaries

- Source: SIS Class Search, 2026-27 Term 2 (strm 2620), a public schedule snapshot.
- Live data: the **2026-12-26 final snapshot** (2026-27 Term 2). 913 courses, 2057 sections (2054 open + 3 closed AIE190x sections), 76 subjects; the About dialog is in sync with 2026-12-26. The previous 2026-12-23 pre-refresh had 903 courses / 2045 sections / 75 subjects; the 2026-11-23 first snapshot had 498 courses / 1574 sections / 53 subjects.
- Class details: on 2026-12-26, SIS Class Detail was read in a read-only way; 913 / 913 courses carry a course-level `detail` object (`units`, `components`, `required_components`, `requirements`, `requirements_text`, `grading`, `instruction_mode`, `medium_of_instruction`, `class_dates`, `description`, `sample_section`). The detail page was opened for one representative section of the course; its fields are course-level.
- Supplement: AIE1902 / AIE1904 are college-run exploration courses that SIS lists with instructor `Staff`; section times and lecturers published on the SAI official course pages have been overlaid since 2026-11-27/28 (`apply_sai.py` + `data/sai_aie*_spring2027.json`, including each section's topic). The SAI pages list 19 sections in total; the current snapshot contains all 19: 16 open + 3 closed (AIE1902 S02, AIE1904 S04/S07). The closed sections are added by `scrape_aie_closed.py` from the all-seats Class Search query and marked Closed.
- Apart from the closed AIE1902 / AIE1904 sections, the snapshot includes open classes only; closed sections are reference-only and are excluded from selection and Auto-combine. Seats and live changes remain authoritative in SIS.
- Static data. No SIS access at runtime, no login.
- Known limits: no seat capacity; `components` / `required_components` and Enrollment Requirements are **course-level** and do not say which LEC is bound to which TUT. Readable SIS pages expose no section-level LEC↔TUT pairing; this site does not invent one — pick sections by type and let SIS validate the combination. Some courses are restricted to a college or year (e.g. the AIE exploration courses); eligibility is not checked here, SIS decides.
- Detail text is kept as written on SIS: requirement lines are preserved verbatim; the five display groups (target students / prerequisite / corequisite / exclusion / other) are only a reading aid. Components whose labels cannot be mapped to a section type code (e.g. `Seminar`) keep their label and are recorded in `detail_meta.notes`; `DDA 6110` and `MBI 6011` require a TUT with no open section in the current Class Search snapshot, which is also recorded.
- Exports: the PNG follows the current theme and language; the ICS repeats weekly over the course's Class Detail `class_dates` (falling back to the term range), does not handle holidays, room changes or exams, and includes fixed blocks.
- Share and AI: selected class numbers are concatenated in the URL `c` parameter; AI / scripts can read that URL without downloading source. Closed or unknown class numbers in `c` are skipped with a notice; local selections are not overwritten until the user edits them.
- AI data layers: `llms.txt` documents the format, fields and on-demand retrieval; `data/index.json` is a compact course index (~56 KB); `data/instructors.json` maps instructors to course codes (open sections only, ~31 KB); `data/subjects/<SUBJECT>.json` holds full course records per subject (usually <90 KB each). The full `data/courses.json` (~1.6 MB) should not be loaded into a model at once.

### Privacy

- No account. No name, student ID or email is collected.
- Selections stay in your browser (localStorage).
- Optional anonymous visit count: a daily hashed marker with a per-day salt. IP and User-Agent are never written to disk. Keys cannot be linked across days or to a person.
- Counting can be disabled in the deployment.

### AI tools and division of work

- **AI tool**: DeepSeek Harness (dsh) web session, model `deepseek-flash`; the 2026-11-23 first build used one scraping subagent, the 2026-12-23 pre-refresh plus Class Detail work was done by a local agent swarm (scraping / frontend / merge / integration checks), and the 2026-12-26 final re-scrape was done by the local agent (dsh).
- **Browser automation**: ego for interaction self-testing and screenshots (~128 screenshots).
- **Human work**: requirements, interaction decisions, copy review, data verification, deployment decisions.
- **Details**: `AI_COLLABORATION_LOG.md` (6 rounds plus follow-up notes: 11-24, the 11-28 data note, the 11-28 feature note, the 12-23 pre-refresh + Class Detail note, and the 12-26 final re-scrape).

### User feedback and improvements

**Key finding (collected 2026-11-24, 2 users)**: a senior STEM student valued the **visual timetable and real-time conflict alignment** most; the class number only simplified the search step. A lower-year psychology student, after a brief trial, pointed out that SIS takes class numbers one at a time, so “copy all” was replaced with one-by-one copying.

**A senior classmate's test**: knowing which courses to take, with the constraints “no 8 a.m. classes, 18 credits, keep Tuesday evening for football training”, he built his timetable in **10 minutes** with BetterSISSearch. Classmates using SIS took about **2 hours**, mostly stuck on conflict checking, and had to use a tablet plus stylus to record course times while searching for combinations. He then spent 20–30 minutes on his study plan and used the tool to find slots for extra courses.

| User | Context | Feedback | Change made | Evidence |
|---|---|---|---|---|
| U1 (senior STEM, same major, 2026-11-24) | Full enrolment flow: 18 credits; no 8 a.m.; Tuesday evening football | 10 minutes vs ~2 hours for peers; conflict checking was the blocker | Done: Auto-combine (no-morning option) + fixed personal blocks, conflicts aligned live | In-app feature; see How to use steps 5–6 and `AI_COLLABORATION_LOG.md` |
| U2 (lower-year psychology student, 2026-11-24) | Brief trial, then a workflow suggestion | Class numbers are entered one by one in SIS; “Copy all” is not usable; the real flow is copy one, paste in SIS, then the next | Done: per-row copy button + “Copy next” progress (0/2 → 2/2); copy-all kept as optional | Screenshot: `assets/fig-confirm.png`; live site updated |

**Planned improvements from this feedback**:

- ✅ One-by-one class number copying: per-row copy button + “Copy next” progress; copy-all kept as optional (done, see U2);
- ✅ Automatic conflict-free section combinations, with a “no 8 a.m.” option (done, see U1);
- ✅ Fixed personal blocks (e.g. Tuesday evening football) in conflict checking (done, see U1);
- Free-slot display: deliberately not built (Auto-combine already answers “when can I add a course” without piling more UI on).

Notes: feedback comes from real use during this term's enrolment period. User identities are not published. Improvements will be tracked in the repository history and screenshots.

### Limitations and next steps

- The live data is the 2026-12-26 final snapshot (2026-27 Term 2). Re-scrape for the next term.
- Seat capacity needs another data source. Out of scope for now.
- Course components and enrollment requirements are course-level; SIS exposes no section-level LEC↔TUT pairing, so the site does not guess — SIS validates the final combination.
- Only 2026-27 Term 2 is supported. Re-scrape for the next term.
