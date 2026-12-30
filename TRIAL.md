# 验收第 3 条 · 模型独立试做结果

**OpenAI Codex（GPT-6）** · [模型输出源码](trial_search.py) · [新增测试](trial_tests.py) · [自动判分 JSON](trial-auto.json) · [单测日志](trial-unittest.txt)

试做只使用[题面](instruction.md)、[未修复起点](initial_search.py)和[公开测试](test_public.py)作为输入。结果是 **145/145 项通过，自动分 80/80，15/15 项单测通过**。没有自动阻断，人工部分没有代填。包内原版报告及原始源码保持不变，仓库根目录副本更名以区分参考解和起点。

## 直接复测，无需解压

从当前提交的仓库根目录运行，Python 3.11+，Linux 或 macOS。判题器由 [grade.py](grade.py)、[cases.py](cases.py)、[worker.py](worker.py) 组成；[评分规则](RUBRIC.md) 中的路径相对完整包。

~~~sh
python3 -B grade.py trial_search.py
python3 -B grade.py search.py
python3 -B grade.py initial_search.py
~~~

每条命令向标准输出写 JSON。试做、参考解及起点的正确项数应依次为 145、145、27。起点状态 blocked；其中 auto.points=20 仅为已通过组的分项小计。合并人审后阻断会令最终成绩为零。

试做测试按原始命名导入 search，在单独的临时目录复测，避免误读仓库根目录的参考解：

~~~sh
python3 -B - <<'PY'
from pathlib import Path
import shutil, subprocess, sys, tempfile
with tempfile.TemporaryDirectory() as tmp:
    for src,dst in [('trial_search.py','search.py'),('trial_tests.py','test_candidate.py'),('test_public.py','test_public.py')]:
        shutil.copyfile(src,Path(tmp)/dst)
    subprocess.run([sys.executable,'-B','-m','unittest','discover','-v'],cwd=tmp,check=True)
PY
~~~

## 核对自动报告

~~~sh
python3 -B - <<'PY'
import json, hashlib
from pathlib import Path
r=json.loads(Path('trial-auto.json').read_bytes())
assert hashlib.sha256(Path('trial_search.py').read_bytes()).hexdigest()==r['sha256']
print(sum(g['correct'] for g in r['groups']),sum(g['cases'] for g in r['groups']),r['auto'],r['auto_blockers'],r['status'])
PY
~~~

## 原始试做记录（下文路径相对于 ZIP 内的 PositionSearch 目录）

### GPT-6 试做与核验 · PositionSearch

2026 年 12 月 29 日，OpenAI Codex（GPT-6）在独立目录内用 instruction.md、初始 search.py 及 test_public.py 完成试做。具体约束来自任务指令和工作目录，没有使用物理隔离。试做未读取参考答案或隐藏评分器，未根据隐藏用例回改。公开测试和题面已与初始包逐字节比对。

试做按段号及段内次序取最终记录，再建倒排。先按候选最少的槽位找文档和值，去重并排序位置，从后向前用双指针确定每个起点可达的最早终点。同一终点可供多个起点使用，而同一位置不能承担两个槽位。试做新增 8 项回归。

Python 3.15.2 下，初始公开单测通过 3/7，试做共通过 15/15 项单测。独立判题通过 145/145 项，自动 80/80，无自动阻断。参见 reports/trial-unittest.txt 和 reports/trial-auto.json。未给人工 20 分打分。

独立穷举位置链，核对 1,024 种五位置文本、360 个查询。另测 125,000 个重复词和 16 槽短语，2,000,000 次倒排访问，命中 124,985 个起点，耗时 0.14091 秒。40,000 个乱序段、10 万条记录及 2 万次稀疏查询，结果符合预期，0.09148 秒。计时为本机单次测量，包含建索引及查询。
