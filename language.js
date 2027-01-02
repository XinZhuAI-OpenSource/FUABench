/* Static labels, control readouts and accessibility text. The Prediction
 * explorer formats its live data in the selected language at render time. */
(() => {
  'use strict';
  const A=window.FUA;
  const dictionary=new Map(Object.entries({
  "Watch agents steer a simulated tokamak with seven voltages. Compare their predictions with plasma measurements and physics simulations.": "回放智能体如何调节七路电压，在托卡马克仿真中控制等离子体。再将模型预测与实测数据和物理仿真结果对照。",
  "Explore control": "探索控制任务",
  "The sampling time is measured from the start of the original EXL-50U discharge. The simulation clock spans 0–400 ms for T1–T3 and 150–500 ms for T4. Each seed column lists the value used by HFM.": "取样时刻从 EXL-50U 原始放电起点计算。仿真回放的时间轴为 T1–T3 的 0–400 ms 和 T4 的 150–500 ms。种子列为实际传给 HFM 的数值。",
  "Sampling time": "取样时刻",
  "EXL-50U equilibrium snapshots": "EXL-50U 初始平衡态取样",
  "Control sections": "控制导航",
  "Gallery": "画廊",
  "Replay": "回放",
  "Method": "方法",
  "Results": "结果",
  "Closed-loop plasma control": "等离子体闭环控制",
  "Track I": "赛道 I",
  "Explore 576 control experiments. Open a recording to follow the plasma boundary, compare signals with their targets and inspect seven voltage requests at each step.": "浏览 576 炮控制实验。打开记录即可逐毫秒查看等离子体边界、对比控制量与目标值，并检查七路电压指令。",
  "Task diagrams": "任务示意图",
  "Select a task to filter recordings.": "选择任务，筛选下方回放。",
  "Select a task to compare two cases.": "选择任务，对比两组案例。",
  "Filter the gallery by task": "按任务筛选画廊",
  "Preview data": "预览数据",
  "Control signals": "控制量",
  "Voltages": "电压指令",
  "Filter episodes": "筛选实验",
  "Recorded episodes. Drag or use arrow keys to rotate. Enter opens the selected episode.": "实验回放画廊。拖动或用方向键旋转，按回车打开选中实验。",
  "Previous column": "上一列",
  "Next column": "下一列",
  "Drag to rotate. Select a card to replay.": "拖动旋转，选择卡片即可回放。",
  "Gallery position": "画廊位置",
  "Prediction sections": "预测导航",
  "Cases": "案例",
  "Examples": "题库",
  "Plasma diagnostics and modeling": "等离子体诊断与建模",
  "Track II": "赛道 II",
  "What can a model infer from a fixed observation? Explore 1,595 questions from MAST discharges and three magnetohydrodynamic simulations.": "给定一组观测，模型能推断出什么？探索来自 MAST 实验放电和三种磁流体力学仿真的 1,595 道题。",
  "Prediction · Method": "预测 · 方法",
  "One question": "一道题",
  "One answer": "一次作答",
  "Every question starts a fresh conversation. The model receives a fixed set of observations and a list of requested quantities. It returns one JSON answer without demonstrations, tools or feedback.": "每道题开启独立会话。模型接收固定观测和待预测量清单，在没有示范、工具或反馈的情况下提交一份 JSON 答案。",
  "Prediction · Results": "预测 · 结果",
  "Where do models excel": "模型擅长哪些任务",
  "GPT Max leads the three supervised models on five of ten tasks. LightGBM scores highest on disruption warning, while the MLP leads on equilibrium reconstruction.": "十项任务中，GPT Max 在五项上超过三种监督学习模型。破裂预警由 LightGBM 领先，磁平衡重建则由多层感知机（MLP）领先。",
  "Comparison CSV": "对比数据 CSV",
  "Learning curves CSV": "学习曲线 CSV",
  "The six shared settings have identical scores in both tables. P0 adds GPT Medium. Coverage averages the ten task percentages equally. GPT Max has 1,594 valid answers out of 1,595 and a mean task coverage of 99.88%.": "两张表中重合的六档配置得分一致。P0 榜单另含 GPT Medium。覆盖率按十项任务的有效率等权平均。以 GPT Max 为例，1,595 题中有 1,594 份有效回答，任务平均覆盖率为 99.88%。",
  "Prediction · 100 examples": "预测 · 100 道样例",
  "Previous episode": "上一炮",
  "Next episode": "下一炮",
  "Close the replay": "关闭回放",
  "View in gallery": "在画廊查看",
  "Skip to content": "跳至正文",
  "FUABench home": "FUABench 首页",
  "Main navigation": "主导航",
  "Overview": "概览",
  "Prediction": "预测",
  "Control": "控制",
  "Method": "方法",
  "Results": "结果",
  "Paper": "论文",
  "Read the paper (opens in a new tab)": "阅读论文（新标签页）",
  "Read paper": "阅读论文",
  "Code on GitHub (opens in a new tab)": "在 GitHub 上查看代码（新标签页）",
  "Code": "代码",
  "Language": "语言",
  "Open navigation": "打开导航",
  "Fusion Use Agent Benchmark": "聚变智能体评测基准",
  "Can an LLM": "大模型能否",
  "predict": "预测",
  "and": "与",
  "control": "控制",
  "plasma?": "等离子体？",
  "Compare model predictions with measured plasma behavior. Then watch each agent adjust seven voltages to steer a simulated tokamak.": "将模型预测与实测数据对照，再回放智能体如何调节七路电压，在托卡马克仿真中控制等离子体。",
  "Explore prediction": "探索预测任务",
  "Replay control": "回放控制实验",
  "Interactive tokamak illustration": "可交互的托卡马克概念图",
  "Conceptual tokamak cutaway showing the central solenoid and the glowing ring of plasma": "托卡马克剖面示意，显示中心螺线管和发光的环形等离子体",
  "Conceptual view of plasma inside a toroidal field": "环形磁场中的等离子体示意",
  "Conceptual view of the outer field coils surrounding the vessel": "真空室外部磁场线圈示意",
  "Illustration view": "装置视图",
  "Cutaway": "剖面",
  "Plasma": "等离子体",
  "Coils": "线圈",
  "Pause background motion": "暂停背景动画",
  "Close annotation": "关闭说明",
  "Concept illustration": "概念示意图",
  "Core questions": "核心题目",
  "Prediction tasks": "预测任务",
  "Control tasks": "控制任务",
  "Control episodes": "控制实验（炮）",
  "Prediction · P0": "预测 · P0",
  "From signals to predictions": "从观测信号到物理预测",
  "Each question gives a model one set of observations. Seven tasks use MAST data and three use simulations. Each model answers without tools or feedback.": "模型根据每题给出的一组观测独立作答，不使用工具，也不接收反馈。七项任务使用 MAST 实验数据，另三项使用仿真数据。",
  "Task scores": "下载分项成绩",
  "Core leaderboard": "核心题集排行榜",
  "1,595 questions × 7 settings · 11,165 responses": "1,595 道题 × 7 种设置 · 11,165 份回答",
  "Leaderboard metric": "榜单指标",
  "Score": "分数",
  "Coverage": "覆盖率",
  "Task leader": "单项最高",
  "100 selected examples": "100 道精选题",
  "Inspect a prediction": "逐题查看预测",
  "Examples are selected by GPT-6.3 max performance on each task. All seven settings use the same three strong, four typical and three weak cases. Scores above use the entire core panel.": "依据 GPT-6.3 Max 在各任务上的表现，每项选出较好 3 题、典型 4 题和较弱 3 题。七种设置对比同一批题目。上方榜单使用完整核心题集。",
  "Prediction task": "预测任务",
  "Model setting": "模型设置",
  "Selected examples": "精选题",
  "Example view": "示例视图",
  "Comparison": "逐题对比",
  "Model input": "模型输入",
  "Context": "物理背景",
  "Example JSON": "示例 JSON",
  "Control · Episode replay": "控制 · 实验回放",
  "Inside a discharge": "走进一次放电",
  "Choose a task. Scrub through a recorded simulation to see how the plasma responded to the agent’s voltage requests.": "选择任务，拖动时间轴，查看仿真中等离子体如何响应智能体的电压指令。",
  "Browse 576 episodes": "浏览全部 576 炮",
  "Initial equilibria and paired seeds": "初始平衡态与配对种子",
  "Each initial equilibrium comes from an EXL-50U discharge. Select a seed set to match disturbances across runs. The table gives the numerical seed sent to the simulator for each pair.": "四个初始平衡态来自 EXL-50U 的不同放电。在同一初态下选择同一组种子，即可在相同扰动下比较不同实验。表中列出实际传给模拟器的种子数值。",
  "Initial": "初态",
  "Shot": "炮号",
  "HFM identifier": "HFM 标识",
  "Tasks": "任务",
  "Featured episodes by task": "各任务代表实验",
  "Axis & current": "磁轴与电流",
  "Fixed shape": "固定形状",
  "Four X-points": "四个 X 点",
  "Ramp & flat-top": "爬升与平顶",
  "Episode player": "实验回放器",
  "Joint tracking": "联合跟踪率",
  "Plasma boundary": "等离子体边界",
  "Open the 3D plasma view": "打开等离子体三维视图",
  "Recorded radial and vertical plasma boundary, in metres": "记录的等离子体径向与垂直边界，单位为米",
  "Current": "当前",
  "Signal": "信号",
  "Simulated signal over the episode. Use the time slider below to move between samples.": "本炮仿真信号。移动下方滑块查看各采样时刻。",
  "Voltage requests": "电压指令",
  "Select a channel": "选择通道",
  "Plot a requested voltage": "查看指定通道的电压指令",
  "The local trace could not be loaded. Keep the assets folder next to index.html.": "无法载入本地轨迹。请将 assets 文件夹与 index.html 放在同一目录。",
  "Try again": "重试",
  "Play episode": "播放本炮",
  "Previous millisecond": "上一毫秒",
  "Next millisecond": "下一毫秒",
  "Elapsed simulation time": "已经过的仿真时间",
  "Playback speed in simulated milliseconds per second": "回放速度，以每秒播放的仿真毫秒数表示",
  "Simulated milliseconds per second": "每秒播放的仿真毫秒数",
  "Trace CSV": "轨迹 CSV",
  "Control · Method": "控制 · 方法",
  "One loop": "一个闭环",
  "Three ways to act": "三种交互方式",
  "The agent reads measurements and targets, then requests seven voltages. The simulation pauses while the agent reasons. Each valid request advances the plasma by one or more 1 ms steps.": "智能体读取测量值和目标，给出七路电压指令。模型推理时仿真暂停。每次有效提交后，仿真向前推进一个或多个 1 ms 的时间步。",
  "Feedback loop": "反馈控制闭环",
  "Observe": "观测",
  "Read the targets, recent measurements and previous requests.": "读取目标、近期观测和前次电压指令。",
  "Decide": "决策",
  "The language model chooses the voltages directly, without an external optimizer.": "语言模型直接选择各通道电压，无需外部优化器。",
  "Simulate": "仿真",
  "The power supplies apply limits. The simulator computes the plasma response.": "电源施加电压限制，模拟器计算等离子体响应。",
  "A separate evaluator compares the true state with each target. The agent never sees the scores.": "独立评估器将真实状态与各项目标逐一比较。智能体看不到评分。",
  "New measurements": "新的测量值",
  "Interaction protocol": "交互协议",
  "Stepwise feedback": "逐步反馈",
  "The agent observes the plasma every millisecond and submits one voltage vector for the next step.": "智能体每毫秒观测一次等离子体，为下一步提交一组电压。",
  "Protocol timeline": "交互协议时间轴",
  "These experiments use the High-Fidelity Model (HFM) developed by ENN Fusion. Initial equilibria come from experimental discharges of the EXL-50U spherical tokamak. All agent control takes place in simulation.": "实验使用新奥聚变开发的高保真模型（HFM），初始平衡态来自 EXL-50U 球形托卡马克的实验放电。所有智能体控制均在仿真中完成。",
  "One GPT decision · T3 · A1": "GPT 的一次决策 · T3 · A1",
  "Four X-points. One missed target": "四个 X 点，一项目标未达标",
  "At 286 ms the agent detects all four X-points, where contours of equal magnetic flux cross. Both pairs are close to their target positions. The secondary pair still misses its flux target.": "在 286 ms 时，智能体检测到四个 X 点，即等磁通线的交点。主副两对 X 点都接近目标位置，但副 X 点的磁通仍超出容差。",
  "Inspect at 286 ms": "查看 286 ms",
  "Appendix E": "附录 E",
  "I1 · #21747 · seed01 · High · xhigh": "I1 · #21747 · seed01 · 高噪声 · Extra High",
  "Inspect a single decision": "查看单次控制决策",
  "Observation": "观测",
  "Request": "电压指令",
  "Next step": "下一步",
  "Reading episode 024…": "正在读取第 024 炮…",
  "Control · Results": "控制 · 实验结果",
  "Where does control hold": "哪些控制任务更容易持续达标",
  "GPT holds steady targets for much of the discharge. Keeping four X-points in place and tracking a moving target prove harder.": "GPT 能在放电的大部分时间里维持稳态目标。同时维持四个 X 点或跟踪变化的目标更具挑战性。",
  "Episode data": "实验数据",
  "Results comparison": "实验结果对比",
  "GPT vs. DeepSeek": "GPT 与 DeepSeek",
  "GPT vs. PPO": "GPT 与 PPO",
  "Metric": "指标",
  "Joint tracking (Q)": "联合跟踪率 (Q)",
  "Survival (SR)": "存活率 (SR)",
  "Normalized score (S₁₀₀)": "归一化得分 (S₁₀₀)",
  "Protocol": "协议",
  "Filter main results by interaction protocol": "按交互协议筛选主实验结果",
  "All": "全部",
  "Measurement": "测量条件",
  "Select measurement condition": "选择测量条件",
  "High": "高噪声",
  "Half": "半噪声",
  "Zero": "零噪声",
  "View episodes": "查看实验",
  "Break down by reasoning effort": "按推理强度细分",
  "The two systems in the paper are ChatGPT-6.3-Astra with Codex CLI and DeepSeek-V4.1-Flash-1214 with DeepSeek Harness. Each model has its own effort scale. Use the protocol selector above to change the sample.": "论文比较的两个系统为通过 Codex CLI 接入的 ChatGPT-6.3-Astra，以及通过 DeepSeek Harness 接入的 DeepSeek-V4.1-Flash-1214。两种模型各有自己的推理强度分档。可使用上方的协议选择器切换样本。",
  "How are episodes scored?": "每炮如何评分？",
  "Q · Joint tracking": "Q · 联合跟踪率",
  "The percentage of planned steps where every requirement passes together. Each qualifying millisecond counts, even across separate intervals.": "所有目标同时达标的步数占计划步数的百分比。每个达标的毫秒都计入，包括不连续的时间段。",
  "SR · Survival": "SR · 存活率",
  "Executed steps divided by planned steps. A simulation can run for the full interval and still miss every joint target.": "已执行步数除以计划步数。仿真即使运行到结束，也有可能从未同时达到所有目标。",
  "· Tracking score": "· 跟踪得分",
  "Each in-tolerance target earns 1 / (1 + (error / tolerance)²) per step. The total is scaled to 100 using all planned steps and targets.": "在容差范围内，每个目标每步获得 1 / (1 + (误差 / 容差)²) 分，再按全部计划步数和目标数归一化至百分制。",
  "Failed and unexecuted steps earn zero tracking credit. Missing and out-of-tolerance values earn zero for their target. The initial state is excluded.": "失败步和未执行的时间步得零分。缺测或超出容差的目标得零分。初始状态不参与评分。",
  "See the scoring rules ↗": "查看评分规则 ↗",
  "Measurement study": "测量条件实验",
  "What changes when the signal clears": "降低噪声和延迟后，表现如何变化",
  "On T3, removing measurement noise and delay increases GPT’s joint tracking rate from 2.01% to 39.49%. All four X-points must be present for the agent to meet the target.": "在 T3 中，去除测量噪声和延迟后，GPT 的联合跟踪率从 2.01% 升至 39.49%。所有四个 X 点必须同时存在才可能达标。",
  "Measurement study task": "选择测量条件实验的任务",
  "T3 · X-points": "T3 · X 点",
  "T4 · Ramp": "T4 · 爬升",
  "GPT joint tracking · A1": "GPT 联合跟踪率 · A1",
  "18 episodes per condition. Noise standard deviation and measurement delay change together.": "每种条件下有 18 炮。测量噪声标准差与测量延迟同步改变。",
  "T3 tracking map": "T3 跟踪时序图",
  "54 episodes": "54 炮",
  "All targets met": "全部目标达标",
  "Unexecuted": "未执行",
  "GPT A1 episodes matched by initial equilibrium, seed set and effort": "按初始平衡态、种子组和推理强度配对的 GPT A1 实验",
  "Each row matches the same initial equilibrium, seed set and effort. Select a point on a strip to inspect that millisecond. Use the arrow keys and Enter with a keyboard.": "每行使用相同的初态、种子组和推理强度。点击色带中的任意位置即可查看该毫秒的回放，也可使用方向键和回车键。",
  "Read the analysis": "阅读分析",
  "Time to act": "决策耗时",
  "Simulation time and wall time": "仿真时间与实际耗时",
  "Even the fastest median decision took over a thousand times longer than the longest update interval. The simulation waits for the agent. Real-time control remains an open challenge.": "即使最快的一组，中位决策耗时也超过最长更新间隔的一千倍。模拟器会等待智能体作答。实时控制仍是一项挑战。",
  "Simulation update": "仿真更新间隔",
  "Range of median read-to-submit times across nine configurations per agent, including client overhead.": "对每个智能体，取九种配置下从读取观测到提交动作的中位耗时范围，计入客户端开销。",
  "Table 5 ↗": "表 5 ↗",
  "Read the FUABench paper (opens in a new tab)": "阅读 FUABench 论文（新标签页）",
  "First page of the FUABench research paper": "FUABench 论文首页",
  "Paper & team": "论文与团队",
  "FUABench: Benchmarking LLM Agents for Direct Tokamak Plasma Control": "FUABench：大语言模型智能体直接控制托卡马克等离子体的评测基准",
  "Zhongguancun Academy": "中关村学院",
  "All author affiliations": "全部作者单位",
  "School of Computer Science and Technology, Tianjin University": "天津大学计算机科学与技术学院",
  "Medical School, Tianjin University": "天津大学医学院",
  "School of Electronic Engineering, Beijing University of Posts and Telecommunications": "北京邮电大学电子工程学院",
  "Beijing ENN Fusion Energy Science and Technology Co., Ltd.": "北京新奥聚变能源科技有限公司",
  "Beijing Key Laboratory of High Magnetic Field Spherical Torus Fusion Energy": "北京市高磁场球形环聚变能重点实验室",
  "Hebei Key Laboratory of Compact Fusion": "河北省紧凑型聚变重点实验室",
  "* Equal contribution · † Corresponding authors": "* 共同第一作者 · † 通讯作者",
  "Cite paper": "引用论文",
  "Back to top": "返回顶部",
  "Plasma in 3D": "等离子体三维视图",
  "Close 3D view": "关闭三维视图",
  "3D plasma surface. Drag or use the arrow keys to rotate. Press Home to reset the view.": "三维等离子体表面。拖动或用方向键旋转，按 Home 恢复视角。",
  "Boundary view": "边界视图",
  "Full surface": "完整曲面",
  "Reset rotation": "重置旋转",
  "Drag to rotate": "拖动旋转",
  "Discharge time": "放电时间",
  "Each frame revolves 32 recorded boundary points around the central axis, assuming toroidal symmetry. Color shows surface lighting.": "在环向对称假设下，每帧将仿真记录的 32 个边界点绕中心轴旋转，重建等离子体曲面。颜色表示表面光照。",
  "Episode library": "实验库",
  "432 main episodes and 144 additional GPT measurement episodes.": "主实验 432 炮，另有 144 炮 GPT 测量条件实验。",
  "Close episode library": "关闭实验库",
  "Reset filters": "重置筛选",
  "Task": "任务",
  "Agent": "智能体",
  "Effort": "推理强度",
  "Equilibrium": "平衡态",
  "Seed set": "种子组",
  "Steps": "步数",
  "Joint tracking rate": "联合跟踪率",
  "Outcome": "结果",
  "Replay": "回放",
  "No episodes match this combination. Try another filter.": "没有符合条件的实验，请调整筛选条件。",
  "Filtered CSV": "筛选结果 CSV",
  "Previous page": "上一页",
  "Next page": "下一页",
  "Cite FUABench": "引用 FUABench",
  "Close citation": "关闭引用窗口",
  "Download .bib": "下载 .bib",
  "Copy BibTeX": "复制 BibTeX"
}));
  const control={
    'Close navigation':'关闭导航','Play background motion':'播放背景动画','Resume background motion':'继续播放背景动画',
    'Central solenoid':'中心螺线管','The CS channel drives this coil. A change in the magnetic flux induces a current in the plasma.':'CS 通道驱动该线圈。磁通变化在等离子体中感应出电流。',
    'Confined plasma':'受约束的等离子体','A tokamak uses magnetic fields to confine a ring of hot, electrically charged gas. Agents must keep several properties within tolerance at the same time.':'托卡马克利用磁场约束环状高温带电气体。智能体必须同时把多项物理量保持在容差范围内。',
    'Poloidal field coils':'极向场线圈','Five pairs of coils help adjust the position and shape of the plasma. Each pair receives one shared voltage request.':'五对线圈共同调节等离子体位置与形状，每对线圈接收同一条电压指令。',
    'Plasma current':'等离子体电流','In the first three tasks, the target current is 400 kA. In T4, the agent has to follow a ramp from 320 to 500 kA.':'前三项任务的目标电流为 400 kA。T4 要求智能体跟踪从 320 kA 爬升至 500 kA 的电流轨迹。',
    'Magnetic confinement':'磁约束','The illustration traces stylized paths around a torus. The episode player below shows the actual simulated plasma boundary in cross-section.':'图中为环形轨迹示意。下方回放器展示仿真记录的等离子体边界截面。',
    'Coil assembly':'线圈组件','Toroidal field coils surround the plasma chamber. The agent commands the central solenoid, five pairs of poloidal field coils and the vertical stabilization circuit.':'环向场线圈围绕真空室分布。智能体向中心螺线管、五对极向场线圈和垂直稳定回路发送指令。',
    'Vertical stabilization':'垂直稳定','T1 disables the built-in vertical stabilizer. In T2–T4, an internal controller assists the agent with vertical stabilization.':'T1 关闭了内置的垂直稳定器。在 T2–T4 中，内置控制器辅助智能体维持垂直稳定。',
    'Step (ms)':'步长 (ms)','Decision':'决策','Each V represents seven voltage requests.':'每个 V 代表七路电压指令。',
    'Read a new observation and request one voltage vector for the next millisecond. Repeat at every step.':'每步读取一次新观测，提交下一毫秒的一组电压。',
    'Four-step sequence':'四步序列','Read once every four steps and plan four voltage vectors. Each step can use a different vector before the next observation.':'每四步读取一次观测，提交四组电压，在下一次观测前逐步执行。',
    'Four-step hold':'四步保持','Read once every four steps. Submit one voltage vector and keep it constant until the next observation.':'每四步读取一次观测，提交一组电压并在这四步内保持不变。',
    'Copying…':'复制中…','Copied':'已复制','Select & copy':'选中并复制','Citation copied to clipboard.':'引用信息已复制到剪贴板。',
    'Select the citation and use your browser’s Copy command.':'请选中引用内容后使用浏览器的复制功能。',
    'X-point errors':'X 点误差','Measured at 286 ms':'286 ms 的测量值','Primary position':'主 X 点位置','Primary flux':'主 X 点磁通',
    'Secondary position':'副 X 点位置','Secondary flux':'副 X 点磁通','Request (V)':'指令 (V)','Previous':'上一步','Next':'下一步',
    'The white marks show each tolerance. The measured secondary flux error exceeds the 200 µWb/rad limit.':'白色标记表示各项容差。测得的副 X 点磁通误差超过 200 µWb/rad 的上限。',
    'GPT changes four paired requests. The central solenoid and vertical stabilization requests stay fixed.':'GPT 调整了四对线圈的电压指令。中心螺线管和垂直稳定回路的电压指令保持不变。',
    'The measured error falls while the true error rises. With a 6 ms sensor delay, this new reading cannot yet reflect the latest request.':'测量误差下降，真实误差却在上升。传感器有 6 ms 延迟，最新指令的影响尚未体现在读数中。',
    'This local example is unavailable. See Appendix E in the paper.':'此示例暂时无法载入，请参阅论文附录 E。',
    'Axis radius':'磁轴半径','Axis height':'磁轴高度','Inner radius':'内半径','Outer radius':'外半径','Elongation':'拉长比',
    'Primary position error':'主 X 点位置误差','Secondary position error':'副 X 点位置误差','Primary flux error':'主 X 点磁通误差','Secondary flux error':'副 X 点磁通误差',
    'Hold 400 kA and keep the magnetic axis within 10 mm of its radial target and 5 mm of its vertical target.':'维持 400 kA 电流，磁轴径向和垂直位置误差分别不超过 10 mm 和 5 mm。',
    'Hold the plasma current, both boundary radii and elongation within tolerance at the same time.':'同时将等离子体电流、内外边界半径和拉长比维持在容差范围内。',
    'Establish four X-points. Keep both pairs close to their target positions and boundary flux while controlling current and radii.':'建立四个 X 点，在控制电流和内外半径的同时，使两对 X 点的位置和磁通均达到要求。',
    'Follow the current ramp from 320 to 500 kA as the shape changes, then hold all four targets through the flat-top.':'在形状变化的同时跟踪从 320 kA 到 500 kA 的电流爬升，并在平顶阶段保持四项目标达标。',
    'On target':'达标时间','Requested':'指令','Joint tracking time':'联合跟踪时间','Elapsed time':'已执行时间','Pair RMS':'成对均方根误差',
    'True error':'真实误差','True state':'真实状态','Limit':'限值','Target':'目标','Tolerance':'容差','Measured':'测量值',
    'Axis':'磁轴','X-points':'X 点','Select again to reset':'再次选择可重置','Boundary unavailable':'边界数据缺失','Initial state':'初始状态',
    'Physical failure':'物理失效','Outside tolerance':'超出容差','Completed':'已完成','Error':'异常','Invalid action':'无效动作',
    'Pause episode':'暂停回放','Tracking signals':'跟踪信号','Performance':'控制表现','Signed error':'有符号误差','Absolute error':'绝对误差',
    'Voltage requests and inputs':'电压指令与输入','The model requests seven voltages. The chart compares this request with the corresponding inputs sent to HFM.':'模型提交七路电压指令。图中比较指令值与实际发给 HFM 的电压输入。',
    'The solid line counts the milliseconds when every target was met. The dashed line counts all executed milliseconds.':'实线表示所有目标同时达标的累计毫秒数，虚线表示仿真已执行的毫秒数。',
    'Pair errors are root mean squares. Gaps indicate a missing X-point or an unavailable measurement.':'成对误差取均方根。曲线空缺表示 X 点缺失或测量不可用。',
    'Signed error is the signal minus its reference at that time. Scoring uses the true state.':'有符号误差为信号减去同时刻的参考值。评分使用真实状态。',
    'Absolute error measures distance from the reference. Scoring uses the true state.':'绝对误差表示与参考值的偏离程度。评分使用真实状态。',
    'The shaded band marks the scoring tolerance. Enable Measured to see the sensor signal available to the controller.':'阴影带表示评分容差。勾选“测量值”可查看控制器收到的传感器信号。',
    'Percentage of planned time when every control target is within tolerance. Higher is better.':'所有控制目标同时落在容差范围内的时间占计划时长的百分比，越高越好。',
    'Percentage of the planned simulation time completed, regardless of tracking accuracy.':'已完成的仿真时间占计划时长的百分比，与跟踪精度无关。',
    'Tracking credit across individual targets, scaled to 100 points. Partial tracking earns credit.':'汇总各目标的跟踪得分并归一化至百分制，部分目标达标也可得分。',
    'View GPT episodes':'查看 GPT 实验','T4 tracking map':'T4 跟踪时序图','Time (ms)':'时间 (ms)',
    'On T3, removing measurement noise and delay raises GPT’s joint tracking rate from 2.01% to 39.49%. The agent has to maintain all four X-points while controlling the current and both radii.':'T3 去除测量噪声和延迟后，GPT 联合跟踪率从 2.01% 升至 39.49%。智能体需在维持四个 X 点的同时控制电流及内外半径。',
    'On T4, the same change raises GPT’s joint tracking rate from 12.63% to 41.54%. The power supplies still delay the commands, even when the agent sees the latest measurements.':'在 T4 中，同样的改变使 GPT 联合跟踪率从 12.63% 升至 41.54%。即使智能体能看到最新测量值，电源仍会延迟执行指令。',
    'Under Zero, GPT maintained four valid X-points for 4,346 of 7,200 ms (60.36%). During those intervals it met all seven requirements 65.42% of the time. The PPO reference reached 87.75% and 64.81%, respectively.':'零噪声条件下，GPT 在 7,200 ms 中有 4,346 ms 维持了四个有效 X 点（60.36%）。其中 65.42% 的时间同时达到全部七项要求。PPO 对应的两个比例分别为 87.75% 和 64.81%。',
    'Under Zero, GPT held the current within tolerance for 5,665 of 6,300 ms. The current and all three shape targets were in range together for 2,617 ms.':'零噪声条件下，GPT 在 6,300 ms 中有 5,665 ms 将电流维持在容差内。电流和三项形状指标同时达标的时间为 2,617 ms。',
    'Fewer than four valid X-points':'有效 X 点少于四个','Current outside tolerance':'电流超出容差','Four X-points, other targets missed':'四个 X 点有效，其他指标未达标',
    'Current in range, other targets missed':'电流达标，其他指标未达标','Four X-points, incomplete tracking':'四个 X 点有效，部分指标未达标','Current in range, shape incomplete':'电流达标，形状未完全达标',
    'Seed':'种子组','Episode ID':'实验序号','Sort by':'排序方式','Joint tracking ↓':'联合跟踪率 ↓','Joint tracking ↑':'联合跟踪率 ↑','Survival ↓':'存活率 ↓','Score ↓':'得分 ↓',
    'High noise':'高噪声','Half noise':'半噪声','Zero noise':'零噪声','High measurement noise and 6 ms delay.':'高噪声，测量延迟 6 ms。',
    'Ultra':'Ultra','Max':'Max','xhigh':'Extra High','low':'Low','high':'High','max':'Max'
  };
  for(const [k,v] of Object.entries(control))dictionary.set(k,v);
  const normal=s=>s.trim().replace(/\s+/g,' ');
  function zh(text){
    const t=normal(text);
    if(!t)return text;
    if(dictionary.has(t)){
      const value=dictionary.get(t);
      return text.replace(text.trim(),()=>value);
    }
    if(t==='.'||t==='?')return t==='.'?'。':'？';
    if(t.startsWith('Learn about ')){
      const label=t.slice(12);
      return '了解'+zh(label[0].toUpperCase()+label.slice(1));
    }
    if(/^\d+ matching episodes?$/.test(t))return '共 '+t.split(' ')[0]+' 炮符合条件';
    if(/^\d+ episodes per cell$/.test(t))return '每格 '+t.split(' ')[0]+' 炮';
    if(t.startsWith('A1 only.')&&t.includes('PPO averages')){
      const phrase=t.includes('Full measurement')?'高噪声，测量延迟 6 ms':t.includes('Half the')?'噪声标准差减半，测量延迟 3 ms':'无测量噪声和测量延迟';
      return '仅使用 A1。'+phrase+'。每个任务中，GPT 取 18 炮的平均值，PPO 取 '+t.match(/PPO averages (\d+)/)[1]+' 炮的平均值。每项任务使用独立训练的 PPO 控制器。此处为描述性比较。';
    }
    if(t.includes('episodes per agent and task')){
      const pr=t.startsWith('All three')?'合并三种协议':'仅使用 '+t.slice(0,2);
      return pr+'。每个智能体在每项任务中取 '+t.match(/(\d+) episodes/)[1]+' 炮的平均值，涵盖两个初始平衡态、三组种子和三档推理强度。高噪声，测量延迟 6 ms。';
    }
    if(t.includes('planned milliseconds meet all targets.')){
      return t.replace('Selected high-performing GPT episode from Appendix D. ','选自附录 D 的 GPT 高分实验。')
        .replace(/^Episode (\d+)\. /,'第 $1 炮。')
        .replace(/(Physical failure|Invalid action|Error) at (\d+) ms\. /,(_,reason,n)=>'第 '+n+' ms '+zh(reason)+'。')
        .replace('Initial state only. ','仅包含初态。')
        .replace(/(\d+) of (\d+) planned milliseconds meet all targets\. /,'计划 $2 ms 中有 $1 ms 满足全部目标。')
        .replace('Chart time starts at 150 ms. ','图中时间从 150 ms 开始。')
        .replace('The curves show this episode only.','曲线仅代表当前这一炮。')
        .replace(' The selected step was never executed. Showing the final recorded state.','所选时间步未执行，当前显示最后一次记录的状态。');
    }
    if(t.startsWith('Simulated boundary at '))return t.replace('Simulated boundary at ','仿真边界，').replace('Boundary unavailable.','边界数据缺失。')
      .replace('valid X-points.','个有效 X 点。').replace('Axis radius ','磁轴半径 ').replace(' millimetres, height ',' mm，高度 ').replace('Radii ','内外半径 ').replace(' and ',' 和 ').replace(' millimetres.',' mm。');
    if(t.includes(' Over eight milliseconds '))return zh(t.split('. ')[0])+'。在 8 ms 内读取 '+t.match(/reads (\d+)/)[1]+' 次观测，选择 '+t.match(/chooses (\d+)/)[1]+' 组电压。';
    if(t.includes('Click to seek')||t.includes(' ms. Target')||t.includes(' ms. Limit')){
      return t.split(', ').map((part,i)=>i?part.replace('unavailable','缺失').replace(' at ','，时间 ').replace('Click to seek or use the time slider.','点击图表或使用时间滑块定位。').replace('Limit ','上限 ').replace('Target ','目标 '):zh(part)).join('，');
    }
    if(t.includes('valid X-points')||t.includes(' · seed')||t.includes('seed0')||t.includes('Select a strip')){
      return t.replace('Replay Episode ','回放第 ').replace('Inspect initial state of Episode ','查看初态，第 ').replace('Episode ','第 ').replace(/第 (\d+),/,'第 $1 炮，')
        .replace(/^Inspect T/,'查看 T')
        .replace(/\b(High|Zero|Half|low|high|max|xhigh)\b/g,x=>dictionary.get(x))
        .replace('Select a strip to open the replay','选择色带查看回放')
        .replace('All targets met','全部目标达标').replace('Fewer than four valid X-points','有效 X 点少于四个')
        .replace('Current outside tolerance','电流超出容差').replace('Four X-points, other targets missed','四个 X 点有效，其他指标未达标')
        .replace('Current in range, other targets missed','电流达标，其他指标未达标').replace('Unexecuted','未执行')
        .replace(' (open final state)','（打开最终状态）');
    }
    if(/ (signed|absolute) error$/.test(t)){
      const target=t.replace(/( ·)? (signed|absolute) error$/,'');
      return zh(target)+' · '+(t.includes('signed')?'有符号误差':'绝对误差');
    }
    if(t.includes(' to HFM'))return text.replace(' to HFM',' 输入 HFM');
    if(t.startsWith('Plot '))return t.replace(/^Plot /,'绘制 ').replace(' voltage',' 电压').replace('No request','未提交');
    return text.replace(/^(.+) voltage$/,'$1 电压')
      .replace(/^(\d+) of (\d+) milliseconds elapsed$/,'已执行 $1 / $2 ms')
      .replace(/^Discharge (\d+) ms$/,'放电时间 $1 ms')
      .replace(/^Measured ·/,'测量值 ·').replace(/^True ·/,'真实值 ·')
      .replace(/^Episode (\d+)$/,'第 $1 炮');
  }

  const original=new WeakMap();
  const excluded='[translate="no"],script,style,pre,noscript,#hero-title,#pred-matrix,#pred-compact,#pred-task,#pred-model,#pred-content,#pred-live,#pred-cases>div,#pred-answer,#pred-brief';
  const attrs=['title','alt','label','aria-label','aria-valuetext'];
  const menu=document.getElementById('language'),hero=document.getElementById('hero-title');
  const title=hero.innerHTML,englishTitle=document.title;
  A.l=(en,cn)=>A.lang==='zh'?cn:en;
  A.trans=s=>A.lang==='zh'&&typeof s==='string'?zh(s):s;
  // Store the original wording, never translate a rendered string twice.
  // Control rerenders can replace just one label while the playhead is moving.
  function translate(node,key){
    const value=key?node.getAttribute(key):node.nodeValue;
    if(!value)return;
    const saved=original.get(node)||{};
    const source=saved[key]?.rendered===value?saved[key].source:value;
    const translated=A.trans(source);
    if(translated===value)return;
    saved[key]={source,rendered:translated};original.set(node,saved);
    if(key)node.setAttribute(key,translated);
    else node.nodeValue=translated;
  }
  function walk(node){
    if(node.nodeType===3){translate(node,'');return;}
    if(node.nodeType!==1||node.matches(excluded))return;
    for(const attr of attrs)if(node.hasAttribute(attr))translate(node,attr);
    for(const child of node.childNodes)walk(child);
  }
  const observer=new MutationObserver(changes=>{
    for(const m of changes){
      if(!m.target.isConnected||m.target.closest(excluded))continue;
      if(m.type==='attributes')translate(m.target,m.attributeName);
      else for(const child of m.addedNodes)if(child.isConnected)walk(child);
    }
  });
  function switchLanguage(lang,updateUrl=false){
    observer.disconnect();
    A.lang=lang;
    document.documentElement.lang=A.l('en','zh-CN');
    document.title=A.l(englishTitle,'FUABench — 聚变智能体评测基准');
    hero.innerHTML=A.l(title,'大模型能否<br><em>控制</em>并<em class="forecast">预测</em><br>等离子体？');
    menu.value=lang;
    menu.setAttribute('aria-label',A.l('Language','语言'));
    document.getElementById('lang-short').textContent=A.l('EN','中文');
    walk(document.body);
    if(lang==='zh')observer.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:attrs});
    if(updateUrl){
      const url=new URL(location.href);
      if(lang==='zh')url.searchParams.set('lang','zh');else url.searchParams.delete('lang');
      try{history.replaceState(null,'',url);}catch{/* Some local file viewers block history changes. */}
    }
    window.dispatchEvent(new Event('fua:lang'));
    window.dispatchEvent(new Event('resize'));
  }
  menu.addEventListener('change',()=>switchLanguage(menu.value,true));
  switchLanguage(new URL(location.href).searchParams.get('lang')==='zh'?'zh':'en');
})();
