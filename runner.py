#!/usr/bin/env python3
"""
Autonomous ML Experiment Runner

后台运行的实验循环脚本。
通过启动 Claude Code 实例来生成实验假设和修改代码。

架构：
runner.py (后台进程)
    │
    ├── 读取 experiment.md 和 results.tsv
    │
    ├── 启动 Claude Code 实例
    │       └── 分析历史、生成假设、修改 train.py
    │
    ├── 运行 train.py
    │
    ├── 解析结果、记录到 results.tsv
    │
    └── 决策 keep/discard
"""

import argparse
import os
import sys
import json
import time
import signal
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple

# 默认配置
DEFAULT_TIMEOUT_MULTIPLIER = 2  # 超时 = time_budget * multiplier
MAX_CONSECUTIVE_FAILURES = 3    # 连续失败次数上限


def get_claude_code_path() -> str:
    """获取 claude-code 可执行文件路径"""
    # 尝试常见的位置
    candidates = [
        "claude",  # PATH 中
        "/usr/local/bin/claude",
        "/usr/bin/claude",
        os.path.expanduser("~/.local/bin/claude"),
    ]
    for candidate in candidates:
        if os.path.exists(candidate) or os.system(f"which {candidate} > /dev/null 2>&1") == 0:
            return candidate
    return "claude"  # 默认


class ExperimentRunner:
    def __init__(self, work_dir: Path, max_experiments: int = 0):
        self.work_dir = work_dir
        self.max_experiments = max_experiments
        self.pid_file = work_dir / "experiment.pid"
        self.control_file = work_dir / "experiment.control"
        self.log_file = work_dir / "experiment.log"
        self.results_file = work_dir / "results.tsv"
        self.experiment_md = work_dir / "experiment.md"
        self.train_script = work_dir / "train.py"

        self.running = True
        self.experiment_count = 0
        self.consecutive_failures = 0

        # 设置信号处理
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

        # Claude Code 路径
        self.claude_path = get_claude_code_path()

    def _handle_signal(self, signum, frame):
        """处理停止信号"""
        self.log("Received stop signal, finishing current experiment...")
        self.running = False

    def log(self, message: str):
        """写入日志"""
        timestamp = datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
        line = f"{timestamp} {message}"
        print(line)
        with open(self.log_file, "a") as f:
            f.write(line + "\n")

    def write_pid(self):
        """写入 PID 文件"""
        with open(self.pid_file, "w") as f:
            f.write(str(os.getpid()))

    def remove_pid(self):
        """删除 PID 文件"""
        if self.pid_file.exists():
            self.pid_file.unlink()

    def check_stop_signal(self) -> bool:
        """检查是否收到停止信号"""
        if self.control_file.exists():
            content = self.control_file.read_text().strip()
            if content == "STOP":
                self.log("Stop signal received via control file")
                return True
        return False

    def generate_experiment_hypothesis(self, config: dict) -> str:
        """
        调用 Claude Code 生成下一个实验假设

        返回：实验描述字符串
        """
        # 读取 results.tsv 历史
        history = ""
        if self.results_file.exists():
            history = self.results_file.read_text()

        # 读取当前代码
        prepare_code = ""
        if (self.work_dir / "prepare.py").exists():
            prepare_code = (self.work_dir / "prepare.py").read_text()

        train_code = ""
        if self.train_script.exists():
            train_code = self.train_script.read_text()

        # 构建 prompt
        prompt = f"""你是一个机器学习实验助手。根据以下信息，生成下一个实验的假设并修改代码。

## 任务定义
- 类型: {config.get('task_type', 'unknown')}
- 评估指标: {config['metric_name']} ({config['metric_direction']})
- 时间预算: {config['time_budget']}秒

## 历史实验结果
{history if history else '这是第一次实验，请实现 baseline'}

## 当前代码

### prepare.py (数据加载与特征工程，可修改)
```
{prepare_code[:3000]}  # 限制长度
```

### train.py (模型定义与训练，可修改)
```
{train_code[:3000]}  # 限制长度
```

## 改进方向建议
1. 特征工程：创建新特征、特征选择、特征变换、缺失值处理等
2. 模型选择：尝试不同的模型架构
3. 超参数调整：学习率、正则化、树深度等
4. 数据处理：采样策略、数据增强等

## 要求
1. 分析历史结果，找出改进方向
2. 提出一个具体的实验假设
3. 修改 prepare.py 和/或 train.py 实现你的假设
4. 保持在时间预算内可完成
5. 输出格式：
   - 第一行：简短的实验描述（10-20字）
   - 后续：修改说明（可选）

请现在修改代码文件。只输出实验描述，不要输出代码。
"""

        # 调用 Claude Code
        self.log("Calling Claude Code to generate hypothesis...")

        try:
            result = subprocess.run(
                [self.claude_path, "-p", prompt, "--allowedTools", "Edit,Read,Write, Glob,Grep,Bash"],
                cwd=self.work_dir,
                capture_output=True,
                text=True,
                timeout=300  # 5分钟超时
            )

            output = result.stdout.strip()
            # 取第一行作为描述
            description = output.split("\n")[0].strip() if output else f"experiment #{self.experiment_count}"

            # 清理描述（移除可能的前缀）
            if description.startswith("实验描述：") or description.startswith("描述："):
                description = description.split("：", 1)[1].strip()

            return description[:50]  # 限制长度

        except subprocess.TimeoutExpired:
            self.log("Claude Code timeout, using default description")
            return f"experiment #{self.experiment_count}"
        except Exception as e:
            self.log(f"Claude Code error: {e}")
            return f"experiment #{self.experiment_count}"

    def parse_experiment_config(self) -> dict:
        """解析 experiment.md 配置"""
        config = {
            "time_budget": 300,  # 默认 5 分钟
            "metric_name": "loss",
            "metric_direction": "minimize",
            "task_type": "unknown",
        }

        if not self.experiment_md.exists():
            return config

        content = self.experiment_md.read_text()

        # 简单解析 key-value
        for line in content.split("\n"):
            line = line.strip()
            if line.startswith("- 时间预算:"):
                budget_str = line.split(":")[1].strip()
                # 解析 "X分钟" 或 "X秒"
                if "分钟" in budget_str:
                    config["time_budget"] = int(budget_str.replace("分钟", "").strip()) * 60
                elif "秒" in budget_str:
                    config["time_budget"] = int(budget_str.replace("秒", "").strip())
                else:
                    config["time_budget"] = int(budget_str)
            elif line.startswith("- 评估指标:"):
                metric_str = line.split(":")[1].strip()
                # 解析 "metric_name (minimize/maximize)"
                parts = metric_str.split("(")
                config["metric_name"] = parts[0].strip()
                if len(parts) > 1:
                    config["metric_direction"] = parts[1].replace(")", "").strip()
            elif line.startswith("- 类型:"):
                config["task_type"] = line.split(":")[1].strip()

        return config

    def read_results(self) -> Tuple[Optional[str], Optional[float]]:
        """读取当前最佳结果"""
        if not self.results_file.exists():
            return None, None

        best_commit = None
        best_metric = None

        with open(self.results_file) as f:
            lines = f.readlines()

        if len(lines) <= 1:  # 只有 header
            return None, None

        for line in lines[1:]:  # 跳过 header
            parts = line.strip().split("\t")
            if len(parts) >= 4 and parts[3] == "keep":
                try:
                    metric = float(parts[1])
                    # 第一个 keep 或者更好的结果
                    if best_metric is None:
                        best_metric = metric
                        best_commit = parts[0]
                except (ValueError, IndexError):
                    continue

        return best_commit, best_metric

    def get_current_commit(self) -> str:
        """获取当前 git commit hash"""
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=self.work_dir,
            capture_output=True,
            text=True
        )
        return result.stdout.strip()[:7]

    def run_experiment(self, config: dict) -> Tuple[Optional[float], str]:
        """运行一次实验，返回 (metric, status)"""
        time_budget = config["time_budget"]
        timeout = time_budget * DEFAULT_TIMEOUT_MULTIPLIER

        self.log(f"Running experiment with timeout {timeout}s...")

        try:
            # 运行训练脚本
            result = subprocess.run(
                [sys.executable, str(self.train_script)],
                cwd=self.work_dir,
                capture_output=True,
                text=True,
                timeout=timeout
            )

            # 写入运行日志
            run_log = self.work_dir / "run.log"
            with open(run_log, "w") as f:
                f.write("=== STDOUT ===\n")
                f.write(result.stdout)
                f.write("\n=== STDERR ===\n")
                f.write(result.stderr)

            # 解析结果
            metric = self._parse_metric(result.stdout + result.stderr, config["metric_name"])

            if metric is None:
                return None, "crash"

            return metric, "success"

        except subprocess.TimeoutExpired:
            self.log("Experiment timed out")
            return None, "timeout"
        except Exception as e:
            self.log(f"Experiment failed: {e}")
            return None, "crash"

    def _parse_metric(self, output: str, metric_name: str) -> Optional[float]:
        """从输出中解析指标值"""
        for line in output.split("\n"):
            if line.startswith(f"{metric_name}:") or line.startswith(f"{metric_name} ="):
                try:
                    # 尝试解析 "metric: value" 或 "metric = value"
                    parts = line.replace("=", ":").split(":")
                    if len(parts) >= 2:
                        value_str = parts[1].strip().split()[0]
                        return float(value_str)
                except (ValueError, IndexError):
                    continue
        return None

    def record_result(self, commit: str, metric: Optional[float],
                      memory_gb: float, status: str, description: str):
        """记录实验结果到 results.tsv"""
        metric_str = f"{metric:.6f}" if metric is not None else "0.000000"
        memory_str = f"{memory_gb:.1f}"

        # 检查文件是否存在，决定是否写 header
        write_header = not self.results_file.exists()

        with open(self.results_file, "a") as f:
            if write_header:
                f.write("commit\tmetric\tmemory_gb\tstatus\tdescription\n")
            f.write(f"{commit}\t{metric_str}\t{memory_str}\t{status}\t{description}\n")

    def git_commit(self, message: str) -> str:
        """创建 git commit，返回 commit hash"""
        subprocess.run(
            ["git", "add", "-A"],
            cwd=self.work_dir,
            check=True
        )
        subprocess.run(
            ["git", "commit", "-m", message],
            cwd=self.work_dir,
            check=True
        )
        return self.get_current_commit()

    def git_reset(self):
        """回滚到上一个 commit"""
        subprocess.run(
            ["git", "reset", "--hard", "HEAD~1"],
            cwd=self.work_dir,
            check=True
        )

    def get_peak_memory(self) -> float:
        """获取峰值内存使用 (GB)"""
        # 如果有 run.log，尝试解析内存
        run_log = self.work_dir / "run.log"
        if run_log.exists():
            content = run_log.read_text()
            for line in content.split("\n"):
                if "peak_vram_mb" in line.lower() or "memory" in line.lower():
                    try:
                        # 尝试解析内存值
                        parts = line.split(":")
                        if len(parts) >= 2:
                            value = float(parts[1].strip().split()[0])
                            # 假设是 MB，转换为 GB
                            if "mb" in line.lower():
                                return value / 1024
                            return value
                    except (ValueError, IndexError):
                        continue
        return 0.0

    def run_single_iteration(self, config: dict) -> bool:
        """运行单次实验迭代，返回是否成功"""
        self.experiment_count += 1

        # 读取历史最佳
        best_commit, best_metric = self.read_results()
        metric_direction = config.get("metric_direction", "minimize")

        # 使用 Claude Code 生成实验假设
        description = self.generate_experiment_hypothesis(config)

        # 检查是否有代码修改
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.work_dir,
            capture_output=True,
            text=True
        )
        has_changes = bool(result.stdout.strip())

        # 提交当前修改
        if has_changes:
            try:
                commit = self.git_commit(f"experiment: {description}")
            except subprocess.CalledProcessError as e:
                self.log(f"Git commit failed: {e}")
                commit = self.get_current_commit()
        else:
            commit = self.get_current_commit()
            description = f"{description} (no changes)"
            self.log("No code changes detected")

        # 运行实验
        self.log(f"Experiment #{self.experiment_count}: {description}")
        metric, status = self.run_experiment(config)
        memory_gb = self.get_peak_memory()

        if status == "crash" or status == "timeout":
            self.log(f"Result: {status}")
            self.record_result(commit, None, 0.0, status, description)
            self.consecutive_failures += 1

            # 回滚
            try:
                self.git_reset()
                self.log("Reset to previous commit")
            except subprocess.CalledProcessError:
                pass

            return False

        self.consecutive_failures = 0

        # 判断是否改进
        is_improvement = False
        if best_metric is None:
            is_improvement = True
        elif metric_direction == "minimize":
            is_improvement = metric < best_metric
        else:
            is_improvement = metric > best_metric

        # 记录结果
        result_status = "keep" if is_improvement else "discard"
        self.record_result(commit, metric, memory_gb, result_status, description)

        # 决策
        if is_improvement:
            self.log(f"Result: {config['metric_name']} = {metric:.6f}")
            self.log(f"Status: KEEP (improved! best so far)")
        else:
            self.log(f"Result: {config['metric_name']} = {metric:.6f}")
            self.log(f"Status: DISCARD (worse)")
            # 回滚
            try:
                self.git_reset()
                self.log(f"Reset to commit {best_commit}")
            except subprocess.CalledProcessError:
                pass

        return True

    def run(self):
        """主循环"""
        self.log("=== Experiment Runner Started ===")
        self.write_pid()

        try:
            config = self.parse_experiment_config()
            self.log(f"Config: time_budget={config['time_budget']}s, "
                    f"metric={config['metric_name']} ({config['metric_direction']})")

            while self.running:
                # 检查停止信号
                if self.check_stop_signal():
                    break

                # 检查实验次数限制
                if self.max_experiments > 0 and self.experiment_count >= self.max_experiments:
                    self.log(f"Reached max experiments ({self.max_experiments})")
                    break

                # 检查连续失败
                if self.consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    self.log(f"Too many consecutive failures ({self.consecutive_failures}), stopping")
                    break

                # 运行实验
                self.run_single_iteration(config)

                # 更新 experiment.md 中的状态
                self._update_experiment_status("running")

            # 循环结束
            self._update_experiment_status("stopped")
            self.log("=== Experiment Runner Stopped ===")

        finally:
            self.remove_pid()

    def _update_experiment_status(self, status: str):
        """更新 experiment.md 中的状态"""
        if not self.experiment_md.exists():
            return

        content = self.experiment_md.read_text()
        lines = content.split("\n")
        updated_lines = []

        for line in lines:
            if line.startswith("- 当前状态:"):
                updated_lines.append(f"- 当前状态: {status}")
            else:
                updated_lines.append(line)

        self.experiment_md.write_text("\n".join(updated_lines))


def main():
    parser = argparse.ArgumentParser(description="Autonomous ML Experiment Runner")
    parser.add_argument("--work-dir", required=True, help="Working directory")
    parser.add_argument("--max-experiments", type=int, default=0,
                       help="Maximum number of experiments (0 = unlimited)")
    parser.add_argument("--daemon", action="store_true",
                       help="Run as daemon (background)")

    args = parser.parse_args()
    work_dir = Path(args.work_dir).resolve()

    if not work_dir.exists():
        print(f"Error: Working directory does not exist: {work_dir}")
        sys.exit(1)

    # 检查是否已有运行中的实例
    pid_file = work_dir / "experiment.pid"
    if pid_file.exists():
        try:
            old_pid = int(pid_file.read_text().strip())
            # 检查进程是否存在
            os.kill(old_pid, 0)
            print(f"Error: Another instance is already running (PID: {old_pid})")
            sys.exit(1)
        except (ValueError, ProcessLookupError):
            # PID 文件存在但进程不存在，删除
            pid_file.unlink()

    runner = ExperimentRunner(work_dir, args.max_experiments)

    if args.daemon:
        # 守护进程模式
        # 双重 fork 避免僵尸进程
        pid = os.fork()
        if pid > 0:
            # 父进程退出
            print(f"Started daemon with PID file: {pid_file}")
            sys.exit(0)

        # 子进程
        os.setsid()

        pid = os.fork()
        if pid > 0:
            sys.exit(0)

        # 孙子进程
        sys.stdout.flush()
        sys.stderr.flush()

        # 重定向标准输出/错误到日志
        with open(runner.log_file, "a") as log:
            os.dup2(log.fileno(), sys.stdout.fileno())
            os.dup2(log.fileno(), sys.stderr.fileno())

        runner.run()
    else:
        # 前台运行
        runner.run()


if __name__ == "__main__":
    main()
