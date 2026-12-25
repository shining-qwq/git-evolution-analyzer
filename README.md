# Git 仓库演化分析系统

使用 Git、Python、pandas 与 SQLite 分析本地仓库，生成可以直接打开的中文交互网页。网页按年、月或全部历史联动显示提交数、作者署名数、文本增删和高频路径。无需启动服务或加载外部资源。

## 快速开始

电子作业包中可直接打开 `output/index.html`。从源码运行需要 Git 和 Python 3.10 及以上版本，推荐使用虚拟环境。在本目录运行下列命令。

```bash
python -m pip install -r requirements.txt
git clone --bare --single-branch --branch 3.1.0 https://github.com/pallets/flask.git flask.git
python analyze.py flask.git --ref 3.1.0 --name pallets/flask
python verify_sample.py flask.git
python -m unittest -v
```

若使用镜像，将克隆地址换为 https://gitee.com/mirrors/flask.git 。使用 `git -C flask.git rev-parse HEAD` 核对结果应为 `ab8149664182b662453a563161aa89013c806dc9`。演示仓库不属于项目源码，请勿提交到版本库。

其他仓库可运行 `python analyze.py "../my-project" --ref HEAD --out output/my-project`。仅处理可信的本地完整仓库。请为不同结果指定独立目录，同名结果会更新。测试脚本中的 verify_sample.py 只用于上面的 Flask 样例。

## 读图与导出

- 热力矩阵格子中的数字是当月提交次数，色阶按次数平方根映射。短横线表示超出观测范围，0 表示范围内没有提交。
- 点击年份或月份查看同期统计，再点或按重置返回全期。下方增删图依次按年、月、有提交的日期汇总。
- 导出按钮保存筛选后的提交明细。零提交月份禁用导出。按署名和路径排名最多展示前六项，同次数按浏览器本地排序。
- 所有数据嵌入 HTML。对非公开仓库运行后，网页、数据库和 CSV 都可能含有作者、路径和提交号，分享前请检查内容。

## 统计口径

选择版本可达的所有非合并提交，包括侧分支上可达的普通提交。按提交者时间戳转 UTC 分月，按原始作者署名区分，不收集邮箱。署名可能含机器人、同名或别名。提交次数不等于工作量。

`git log --numstat -z -M50%` 以空字节分隔路径。重命名按新路径计一次，不跨历史合并同一文件的不同路径。二进制文件记一次变更，行数记 0。文本统计包含文档、测试、配置等。空提交保留，缺失月份补零。程序在内存中处理日志，适用于中小型仓库。

| 文件 | 用途 |
| --- | --- |
| analyze.py | 采集、解析、聚合、持久化与页面生成 |
| dashboard.html | 网页模板，由脚本填充数据后使用 |
| test_analyze.py | 不需要联网的单元测试 |
| verify_sample.py | 独立读取 Git 日志，核验样例数据库与 CSV |
| output/index.html | 离线交互页面 |
| output/git_history.db | SQLite 数据库，含 commits、changes、monthly 三张表 |
| output/commits.csv | 逐条提交记录，用 SHA 与 changes 表连接 |
| output/monthly.csv | 月度汇总，authors 是当月去重署名数，不能直接累加 |

## 样例校验

Flask 3.1.0 共 5,375 次可达提交，剔除 1,657 次合并后保留 3,718 次，涉及 838 个作者署名，8,901 条文件变更。数据来源为 [pallets/flask](https://github.com/pallets/flask/tree/3.1.0)，本项目不包含其源码。课程资料见 [open-lecture-notes](https://github.com/zhileiren/open-lecture-notes) 与 [ipynbs](https://github.com/zhileiren/ipynbs)。
