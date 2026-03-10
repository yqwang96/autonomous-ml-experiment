---
name: autonomous-ml-experiment
description: Use when user provides data and wants to train/optimize ML models autonomously. Triggers: "帮我训练模型", "优化这个模型", "auto experiment", "自动实验", "机器学习实验", raw data files with modeling goal. Handles multi-turn clarification, project setup, and iterative experimentation loop.
---

# Autonomous ML Experiment

## Overview

让 AI Agent 自主进行机器学习实验。从用户提供的数据和描述出发，通过多轮澄清理解任务，自动搭建项目结构，然后**在后台**进入实验循环。

**核心原则：**
- 前台：澄清 + 搭建（需要用户交互）
- 后台：实验循环（自动运行，不阻塞）

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    前台阶段 (阻塞)                               │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐                  │
│  │ 多轮澄清  │ → │ 项目搭建  │ → │ 生成计划  │                  │
│  └──────────┘    └──────────┘    └──────────┘                  │
│       ↑                                               │         │
│       └───────────── 用户交互 ────────────────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    后台阶段 (非阻塞)                             │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐                  │
│  │ 启动守护  │ → │ 实验循环  │ → │ 记录结果  │                  │
│  │ 进程      │    │ (独立进程)│    │ (append)  │                  │
│  └──────────┘    └──────────┘    └──────────┘                  │
│                         │                                        │
│                         ↓                                        │
│                  ┌──────────┐                                   │
│                  │ 用户可查看 │                                   │
│                  │ 日志/结果  │                                   │
│                  └──────────┘                                   │
└─────────────────────────────────────────────────────────────────┘
```

## Commands

| Command | Purpose |
|---------|---------|
| `/autonomous-ml-experiment` | 前台：澄清 + 搭建 + 启动后台循环 |
| `/autonomous-ml-experiment status` | 查看实验状态和最新结果 |
| `/autonomous-ml-experiment logs` | 查看实验日志 (tail -f) |
| `/autonomous-ml-experiment stop` | 停止后台实验 |
| `/autonomous-ml-experiment resume` | 恢复/继续后台实验 |
| `/autonomous-ml-experiment results` | 查看 results.tsv |

## Workflow

### Phase 1: Clarification (前台，阻塞)

**目标：** 收集足够信息生成 experiment.md

**必须澄清的问题：**

| 类别 | 问题 |
|------|------|
| 任务类型 | 分类？回归？聚类？生成？其他？ |
| 评估指标 | 用什么指标评估？方向（min/max）？ |
| 数据细节 | 目标列？特征列？数据划分方式？ |
| 资源约束 | 时间预算？GPU/内存限制？ |
| 方法偏好 | 深度学习？传统ML？都可以？ |
| 禁止事项 | 有没有不能用的特征/方法？ |
| 后台运行 | 实验次数限制？还是一直运行？ |

**澄清示例：**
```
用户: 数据: sales.csv, 预测销量
Agent: 几个问题确认：
       1. 销量是连续值还是分类？(回归 vs 分类)
       2. 目标列是哪一列？
       3. 有时间信息吗？(预测"下个月"需要时序)
       4. 评估指标用 RMSE 可以吗？
       5. 每次实验时间预算多久？
       6. 后台运行多少次实验？（或不限制，手动停止）
```

### Phase 2: Project Setup (前台，阻塞)

**生成文件结构：**

```
ml-experiment/
├── experiment.md      # 实验计划（Agent 行动指南）
├── prepare.py         # 数据加载、特征工程（可修改）
├── evaluate.py        # 评估函数（只读，保证公平性）
├── train.py           # 模型定义、训练循环（可修改）
├── results.tsv        # 实验记录
├── experiment.log     # 后台实验日志
├── experiment.pid     # 后台进程 PID
└── data/              # 数据目录（软链接或复制）
```

**experiment.md 模板：**

```markdown
# 实验计划：[任务名称]

## 任务定义
- 类型: [分类/回归/聚类/生成]
- 目标: [具体描述]
- 评估指标: [metric_name] ([minimize/maximize])

## 数据
- 训练集: [路径]
- 验证集: [路径]
- 目标列: [列名]
- 特征列: [列名或"全部除目标"]

## 约束
- 时间预算: [X分钟/次]
- 资源限制: [GPU型号/内存]
- 不允许: [安装新依赖/修改评估函数/...]

## 后台运行
- 最大实验次数: [N 或 unlimited]
- 当前状态: [running/stopped/completed]

## Git 管理
- 分支: ml-experiment/<tag>
- 成功: 保留 commit
- 失败: reset 回滚

## 结果记录
文件: results.tsv
格式: commit\tmetric\tstatus\tdescription
```

### Phase 3: Git Setup (前台，阻塞)

```bash
# 如果不是 git 仓库，初始化
git init

# 创建实验分支
git checkout -b ml-experiment/<tag>

# 初始提交
git add .
git commit -m "Initialize ML experiment project"

# 添加 .gitignore
echo "results.tsv" >> .gitignore
echo "experiment.log" >> .gitignore
echo "experiment.pid" >> .gitignore
echo "*.pyc" >> .gitignore
echo "__pycache__/" >> .gitignore
```

### Phase 4: Start Background Loop (前台启动，后台运行)

**启动命令：**

```bash
# 启动后台实验循环
python ~/.claude/skills/autonomous-ml-experiment/runner.py \
  --work-dir ./ml-experiment \
  --max-experiments 100 \
  --daemon
```

**用户会看到：**
```
=== ML Experiment Started ===
Task: 销量预测 (回归)
Metric: RMSE (minimize)
Time Budget: 10分钟/次
Max Experiments: 100

Background PID: 12345
Log file: ml-experiment/experiment.log

Commands:
  /autonomous-ml-experiment status   # 查看状态
  /autonomous-ml-experiment logs     # 查看日志
  /autonomous-ml-experiment stop     # 停止实验
  /autonomous-ml-experiment results  # 查看结果

实验将在后台运行。你可以继续做其他事情。
============================
```

## Background Experiment Loop

`runner.py` 在后台执行以下循环：

```python
while running and experiment_count < max_experiments:
    # 1. 读取 experiment.md 了解约束
    # 2. 读取 results.tsv 了解历史
    # 3. 分析并生成实验假设
    # 4. 修改 train.py
    # 5. git commit
    # 6. 运行实验 (timeout = time_budget * 2)
    # 7. 解析结果
    # 8. 记录到 results.tsv
    # 9. 决策: keep 或 reset
    # 10. 更新 experiment.log
```

**日志格式 (experiment.log)：**

```
[2026-03-10 10:00:00] Experiment #1: baseline (XGBoost)
[2026-03-10 10:10:15] Result: RMSE = 156.2
[2026-03-10 10:10:15] Status: KEEP (best so far)
[2026-03-10 10:10:16] Experiment #2: add time features
[2026-03-10 10:20:30] Result: RMSE = 142.3
[2026-03-10 10:20:30] Status: KEEP (improved! -13.9)
[2026-03-10 10:20:31] Experiment #3: try deep network
[2026-03-10 10:35:00] Result: RMSE = 148.5
[2026-03-10 10:35:00] Status: DISCARD (worse)
[2026-03-10 10:35:01] Reset to commit def5678
...
```

## Runner Script (runner.py)

**位置：** `~/.claude/skills/autonomous-ml-experiment/runner.py`

**功能：**
1. 独立进程运行实验循环
2. 写入 PID 文件供监控/停止
3. 实时追加日志
4. 支持优雅停止（检查 PID 文件）
5. 支持最大实验次数限制

**参数：**
```bash
python runner.py \
  --work-dir ./ml-experiment \  # 工作目录
  --max-experiments 100 \        # 最大实验次数 (0 = unlimited)
  --daemon                       # 后台运行
```

**停止机制：**
```bash
# 方式1: 通过 stop 命令
echo "STOP" > ./ml-experiment/experiment.control

# 方式2: 直接杀进程
kill $(cat ./ml-experiment/experiment.pid)
```

## Git 管理规则

### Commit 格式

```
experiment: 尝试XXX改进
experiment: 添加YYY特征
experiment: 调整ZZZ超参数
```

### 状态流转

```
           ┌──────────┐
           │  开始    │
           └────┬─────┘
                ↓
           ┌──────────┐
           │ 修改代码 │
           └────┬─────┘
                ↓
           ┌──────────┐
           │  commit  │
           └────┬─────┘
                ↓
           ┌──────────┐
           │ 运行实验 │
           └────┬─────┘
                ↓
        ┌───────┴───────┐
        ↓               ↓
   ┌─────────┐    ┌─────────┐
   │ 改进了  │    │ 没改进  │
   └────┬────┘    └────┬────┘
        ↓               ↓
   ┌─────────┐    ┌──────────┐
   │   keep  │    │  reset   │
   └────┬────┘    └────┬─────┘
        ↓               ↓
        └───────┬───────┘
                ↓
           ┌──────────┐
           │ 下一轮   │
           └──────────┘
```

### results.tsv 格式

```
commit	val_loss	memory_gb	status	description
abc1234	0.156		keep	baseline (XGBoost)
def5678	0.142		keep	add time features
ghi9012	0.148		discard	try deep network
jkl3456	0.138		keep	increase n_estimators
```

**注意：** results.tsv 不提交到 git（加入 .gitignore）

## Subcommands

### status

```bash
/autonomous-ml-experiment status
```

输出：
```
=== ML Experiment Status ===
State: RUNNING
PID: 12345
Experiments: 15/100 (unlimited)
Best Metric: RMSE = 0.138 (commit: jkl3456)
Last Experiment: #15, 2 minutes ago
Current Branch: ml-experiment/sales-prediction
============================
```

### logs

```bash
/autonomous-ml-experiment logs      # 最后 50 行
/autonomous-ml-experiment logs -f   # 实时跟踪 (tail -f)
/autonomous-ml-experiment logs 100  # 最后 100 行
```

### stop

```bash
/autonomous-ml-experiment stop
```

输出：
```
Stopping experiment loop...
Waiting for current experiment to finish...
Stopped. Final state saved.
Best result: RMSE = 0.138 (commit: jkl3456)
To resume: /autonomous-ml-experiment resume
```

### resume

```bash
/autonomous-ml-experiment resume
```

如果实验已停止，从当前最佳状态继续：
```
Resuming experiment loop...
Current best: RMSE = 0.138
Starting from commit: jkl3456
Background PID: 12346
```

### results

```bash
/autonomous-ml-experiment results
```

输出：
```
=== Experiment Results ===
#    Metric    Status    Description
1    0.156     keep      baseline (XGBoost)
2    0.142     keep      add time features
3    0.148     discard   try deep network
...
15   0.138     keep      increase n_estimators

Best: #15, RMSE = 0.138
============================
```

## 常见任务类型处理

### 分类任务
- 指标：accuracy, F1, AUC, precision, recall
- 常用方法：XGBoost, LightGBM, 神经网络
- 关键调参：学习率、树深度、正则化

### 回归任务
- 指标：MSE, RMSE, MAE, R²
- 常用方法：XGBoost, LightGBM, 线性模型
- 关键调参：学习率、正则化、特征工程

### 时序任务
- 指标：RMSE, MAE, MAPE
- 关键：正确划分（不能随机划分）
- 常用方法：LSTM, Prophet, 时序特征

### NLP 任务
- 指标：perplexity, BLEU, F1
- 常用方法：Transformer, 预训练模型
- 关键：tokenizer、序列长度

## 实验策略

### 阶段 1: Baseline
- 最简单可行的模型
- 建立性能基准
- 了解数据特性

### 阶段 2: 快速迭代
- 特征工程
- 模型选择
- 超参数粗调

### 阶段 3: 精细优化
- 超参数精调
- 集成方法
- 模型压缩

### 阶段 4: 深入分析
- 错误分析
- 特征重要性
- 尝试新方法

## 常见问题处理

| 问题 | 处理方式 |
|------|---------|
| OOM (内存不足) | 减小 batch size、模型规模、使用梯度累积 |
| 训练不收敛 | 检查学习率、数据归一化、梯度裁剪 |
| 过拟合 | 增加正则化、数据增强、早停 |
| 欠拟合 | 增加模型容量、减少正则化、更多特征 |
| 训练太慢 | 简化模型、减少数据、使用更高效实现 |
| 指标震荡 | 降低学习率、增加 batch size |

## 简洁原则

```
同等效果下：
- 简单模型 > 复杂模型
- 少代码 > 多代码
- 可解释 > 黑盒
- 删除代码改进 > 添加代码改进
```

**权衡：** 0.001 改进 + 50 行复杂代码 → 不值得
**好例子：** 删代码 + 相同效果 → 值得保留

## Red Flags

停止并记录到日志：
- 准备修改 evaluate.py（只读！评估函数不可修改）
- 准备安装新依赖
- 同样的失败实验超过 3 次
- 指标没有实质性改进（<0.0001）连续 10 次
- 代码变得难以理解

## Integration

```
autonomous-ml-experiment
    │
    ├── 前台: 多轮澄清 + 项目搭建
    │       └── 使用 AskUserQuestion
    │
    ├── 后台: runner.py 实验循环
    │       └── 独立 subprocess
    │
    └── 监控: status/logs/stop/resume
            └── 通过 PID 文件和日志文件
```
