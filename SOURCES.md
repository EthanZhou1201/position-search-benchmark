# 来源、复核步骤与拟议用途

2026 年 12 月 29 日 · ClawHunt 22731（客户题号 13718）· Egret Studio AI 2736

## 内容清单

- 题面与初始项目：针对“搜索引擎内核 · Bug Fixing”制作独立协议。instruction.md 与 environment/ 描述 乱序段、整篇覆盖和按位置查询的错误索引。没有使用任何真实用户记录、生产日志、客户私有代码或外部数据集。
- 参考解：solution/search.py 与 test_candidate.py 为本项目编写。先整篇消除旧版，再查每个起点的严格后继，用累加间隙选择合法命中。
- 验收材料：judge/ 包含判定程序、输入构造和人工评分规约。44 个定向输入；种子 22731000 至 22731031 各生成 5 个段，文档号 1 至 7，含删除、空值、同义词和词表 a/b/c/A。每段历史配 18 个查询，另用段逆序和同义词、字段名重复变换，总计 96 例。最后 5 组检验长链、稀疏检索、重写与并列截断。 评测与作者实现分别制作，未将参考解作为验收预期值的生成器。
- 模型试做：试做、题目和程序为本次使用 OpenAI Codex（GPT-6）生成。trial/ 内实现与其补充测试为独立工作目录中的真实模型输出。试做与参考解基于同一公开接口和起始代码，因而可能保留相同骨架。 运行信息保存在 reports/，人工分未填。
- 来源复核：检查公开起点、参考解和试做源码与三份自动判分报告的对应关系。以下 Python 代码在解压后的根目录中运行，核对完整摘要，并输出各组总输入数量；时长可随机器变化。

```python
import hashlib, json
from pathlib import Path

for name, folder in [('initial', 'environment'), ('reference', 'solution'), ('trial', 'trial')]:
    report = json.loads(Path('reports', name + '-auto.json').read_bytes())
    data = Path(folder, 'search.py').read_bytes()
    assert report['sha256'] == hashlib.sha256(data).hexdigest()
    print(name, sum(row['cases'] for row in report['groups']), report['auto'], report['status'])
```

## 依赖与许可

使用 Python 3.11 或以上的标准库，解释器和库不随包分发，参见 [Python 许可说明](https://docs.python.org/3/license.html)。可选 Harbor 任务按 [Harbor 官方配置](https://docs.harborframework.com/tasks/configuration) 和 [验证器格式](https://docs.harborframework.com/tasks/verifier) 编排，基础环境引用 [Docker 官方 Python 镜像](https://hub.docker.com/_/python)，具体标签见 Harbor/environment/Dockerfile。不分发镜像、框架、第三方源码或模型权重。未使用购买素材。

本项目有权许可的自制题面、源代码、合成样本、答案和记录拟供买方开展 AI 模型训练、微调、测试、评估及为此进行的复制、标注、改写和加工。具体授权以权利人与买方确认的订单条款为准。本说明不代替签约，也不转让第三方服务和运行环境的使用权。评测保留集与训练材料宜分开管理，避免参考解或变体泄漏。
