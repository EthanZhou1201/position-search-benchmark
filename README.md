# PositionSearch · 分段索引与短语检索

给一份搜索索引输入两个更新段。文档 17 的旧标题是“蓝色 灯”，整篇替换后只剩正文。查询旧标题，为什么还能找到文档 17？这个 Python 修复题同时覆盖删除后重建、同义词位置、重复词、总间隙和多值边界。

**[完整工程 · PositionSearch-13718.zip](PositionSearch-13718.zip)** · 37 个文件 · 67,234 字节  
SHA-256: `c724ec7f7eca61ea28575f686a1467c3d7d4ce965f52b39621558fd0a7c8a784`

[题面](instruction.md) · [参考实现](search.py) · [公开测试](test_public.py) · [新增回归测试](test_candidate.py) · [评分与阻断条件](RUBRIC.md) · [来源与用途](SOURCES.md)

## 评审复现

在仓库根目录运行，使用 Python 3.11+ 标准库。程序在本地生成合成数据，无需 API、密钥或网络。

~~~sh
python3 -m zipfile -e PositionSearch-13718.zip .
cd PositionSearch
python3 -B judge/grade.py solution/search.py
python3 -B judge/grade.py trial/search.py
python3 -B -m unittest discover -s trial -v
~~~

验收共 145 项：44 项定向输入、96 项固定种子和变形测试、5 项规模测试。实测如下。自动部分满分 80，另有 20 分留待人工复核，不将自动分视为最终分。

| 实现 | 通过数 | 自动分 | 自动阻断记录 |
| --- | ---: | ---: | ---: |
| 起点 environment/search.py | 27/145 | 20/80 | 11 |
| 参考解 solution/search.py | 145/145 | 80/80 | 0 |
| 模型独立试做 trial/search.py | 145/145 | 80/80 | 0 |

在解压后的 PositionSearch 目录运行以下两条命令可复现原始缺陷。预期原始程序出现失败：7 个公开测试中 3 个历史用例通过、4 个错误被复现。

~~~sh
python3 -B -m unittest discover -s environment -v
python3 -B judge/grade.py environment/search.py
~~~

## 目录与分发

仓库顶层的 search.py 和两份测试是从包中逐字节复制的参考解与测试，便于直接审阅。完整交付以 ZIP 内目录为准。题面和评分表中的路径均相对于解压后的 PositionSearch 目录。

- 给作答者：instruction.md 和 environment/。应从有缺陷的环境起步，勿把顶层参考解当起始文件。
- 给评审：solution/、judge/、trial/、reports/ 含参考解说明、验收脚本、模型输出及运行记录。
- Harbor/：可选的独立任务结构，附环境、解题和验证入口。完成路径映射联调，未实跑 Docker。

本项目用 AI 辅助制作，数据为合成样本。仓库公开含参考解、试做和评测输入，不宜作为保密盲测集直接复用。详见 SOURCES.md。
