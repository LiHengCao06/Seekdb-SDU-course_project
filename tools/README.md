# 本地中文馆藏导入

输入是课程组本地取得的中文图书数据集工作包.zip。仅使用其中 books_douban_60671_clean.csv 的书目信息和 books_douban_168k_clean.csv 的分类。工作包说明对应上游为 YuShuishen123/Python_crawler 与 lanbing510/DouBanSpider，未确认数据再分发许可。原始包、派生 CSV、向量缓存和数据库均保留在本机。

在仓库根目录运行。第一步也可使用 Windows Python 3.12。已经有 catalog.csv 的同学可从第二步开始。整合版服务在最后导入前应正常停止，备份数据目录。环境准备见仓库首页。

```bash
python3 tools/prepare_catalog.py /path/to/中文图书数据集工作包.zip
OMP_NUM_THREADS=4 ~/seekdb-labs/lab3/.venv/bin/python tools/encode_catalog.py
~/seekdb-labs/library-core/.venv/bin/python -m tools.import_catalog
~/seekdb-labs/library-core/.venv/bin/python -m backend.app.library serve
```

CSV 采用 UTF-8 BOM。按题名和首位作者匹配标签，要求题名含汉字且 ISBN-13 校验通过。按评价人数优先选同题名版本，排除六本演示书，按分类轮流选取一万种。每种书保留来源作者署名，未拆分多人署名。标签是来源分类，可能不准确。summary 是标签、作者和出版社拼接的书目描述，没有原书内容摘要。原始出版日期与出版社独立保留在 CSV，日期可能不完整。copies 为 ISBN 尾数确定的模拟库存。

向量与应用使用同一 BGE 模型及文本格式。导入器验证文件指纹，每批 250 条在一个事务中写书目、作者关系、向量和 DONE 任务。既有 ISBN 不覆盖，失败后可重跑。已导入图书的后续变化由管理员页面和后台同步处理。
