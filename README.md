# Autonomous ML Experiment

Based on [@karpathy's autoresearch](https://github.com/karpathy/autoresearch), which only supported LLM training.

I extended it into a **general-purpose ML experimentation tool**. Now it supports classification, regression, time-series, and NLP tasks.

```
/autonomous-ml-experiment
```

Give data → Answer a few questions → AI runs experiments in background → Wake up to best results

## Features

- **Simple to use**: Just provide your data and describe the goal
- **Fully automated**: AI analyzes history, generates hypotheses, modifies code, runs experiments
- **Smart version control**: Git-based experiment tracking - keeps improvements, discards failures
- **Background execution**: Run experiments while you sleep
- **Multiple task types**: Classification, regression, time-series, NLP

## How It Works

### Phase 1: Clarification (interactive)
- Task type: classification/regression/time-series/NLP?
- Evaluation metric and direction (minimize/maximize)?
- Target column and features?
- Time budget per experiment?
- Max number of experiments?

### Phase 2: Project Setup (interactive)
- Creates project structure with `prepare.py`, `train.py`, `evaluate.py`
- Generates `experiment.md` with all constraints

### Phase 3: Background Loop (automated)
```
while running:
    1. Read experiment.md and results.tsv
    2. Analyze history and generate hypothesis
    3. Modify train.py
    4. Git commit
    5. Run experiment
    6. Parse results
    7. Record to results.tsv
    8. If improved: keep, else: git reset
```

## Commands

| Command | Purpose |
|---------|---------|
| `/autonomous-ml-experiment` | Start: clarify + setup + launch background loop |
| `/autonomous-ml-experiment status` | Check status and latest results |
| `/autonomous-ml-experiment logs` | View experiment logs (tail -f) |
| `/autonomous-ml-experiment stop` | Stop background experiments |
| `/autonomous-ml-experiment resume` | Resume/continue background experiments |
| `/autonomous-ml-experiment results` | View results.tsv |

## Project Structure

```
ml-experiment/
├── experiment.md      # Experiment plan (agent's guide)
├── prepare.py         # Data loading, feature engineering (modifiable)
├── evaluate.py        # Evaluation function (read-only for fairness)
├── train.py           # Model definition, training loop (modifiable)
├── results.tsv        # Experiment records
├── experiment.log     # Background experiment logs
├── experiment.pid     # Background process PID
└── data/              # Data directory (symlink or copy)
```

## Supported Tasks

### Classification
- Metrics: accuracy, F1, AUC, precision, recall
- Models: XGBoost, LightGBM, neural networks
- Key tuning: learning rate, tree depth, regularization

### Regression
- Metrics: MSE, RMSE, MAE, R²
- Models: XGBoost, LightGBM, linear models
- Key tuning: learning rate, regularization, feature engineering

### Time-Series
- Metrics: RMSE, MAE, MAPE
- Key: proper time-based split (no random split)
- Models: LSTM, Prophet, time-series features

### NLP
- Metrics: perplexity, BLEU, F1
- Models: Transformer, pre-trained models
- Key: tokenizer, sequence length

## Experiment Strategy

### Stage 1: Baseline
- Simplest viable model
- Establish performance benchmark
- Understand data characteristics

### Stage 2: Quick Iteration
- Feature engineering
- Model selection
- Rough hyperparameter tuning

### Stage 3: Fine Optimization
- Precise hyperparameter tuning
- Ensemble methods
- Model compression

### Stage 4: Deep Analysis
- Error analysis
- Feature importance
- Try new approaches

## Compatibility

Works with AI coding tools that support skills/MCP:

- ✅ Claude Code
- ✅ OpenClaw
- ✅ Cursor
- ✅ Other skill-compatible tools

## Installation

1. Copy the `autonomous-ml-experiment` folder to your skills directory:
   ```bash
   cp -r autonomous-ml-experiment ~/.claude/skills/
   ```

2. Use the skill in your AI coding tool:
   ```
   /autonomous-ml-experiment
   ```

## Inspiration

This project is inspired by and extended from [@karpathy's autoresearch](https://github.com/karpathy/autoresearch). The original project focused on LLM training only; this version generalizes the concept to support all common ML tasks.

## License

MIT
