"""Prepare a deterministic catalog from two CSV members without extracting the archive."""
import csv
import io
import re
import sys
import zipfile
from collections import defaultdict, Counter
from pathlib import Path

def records(archive, basename):
    name, = [n for n in archive.namelist() if n.endswith("/" + basename)]
    with io.TextIOWrapper(archive.open(name), encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            yield {k: " ".join(v.split()) for k, v in row.items()}

def key(title, author):
    return title, author.removeprefix("作者/译者：").split("/")[0].replace(" ", "")

def valid_isbn(s):
    return re.fullmatch(r"97[89][0-9]{10}", s) and sum(int(x)*(1+2*(i%2)) for i,x in enumerate(s)) % 10 == 0

def prepare(source):
    tags = defaultdict(set)
    groups = defaultdict(list)
    used = {"9787536692930","9787301174821","9787300000008","9787111636243"}
    titles = {"三体","乡土中国","数据库入门","人工智能：现代方法","山间来信","色彩练习"}
    with zipfile.ZipFile(source) as archive:
        for r in records(archive, "books_douban_168k_clean.csv"):
            if r["category"]:
                tags[key(r["title"], r["author"])].add(r["category"])
        def score(r):
            return -float(r["rating_count"] or 0)
        for r in sorted(records(archive, "books_douban_60671_clean.csv"), key=score):
            title, author, isbn = r["title"], r["author"], r["isbn"]
            labels = tags.get(key(title, author))
            if not labels or not valid_isbn(isbn) or isbn in used or title in titles:
                continue
            if not re.search("[一-鿿]", title) or len(title)>255 or not author or len(author)>120:
                continue
            if re.search(r"^未知$|^暂无|^无$|^不详$|^nan$|^None$|https?://",author):
                continue
            priorities = "数据库 机器学习 数据结构 算法 编程 科幻 数学 计算机 科普 传记 心理 经济 哲学 社会学 历史".split()
            topics = sorted(labels,key=lambda t:(priorities.index(t) if t in priorities else 99,t))
            publisher = r["publisher"].strip()
            summary = "书目标签：" + "、".join(topics) + "。作者：" + author + "。"
            if publisher and len(publisher)<65:
                summary += "出版：" + publisher + "。"
            groups[topics[0]].append((isbn,title,author,topics[0],summary,2+int(isbn[-2:])%4,publisher,r["pub_date"]))
            titles.add(title)
            used.add(isbn)
    # Round-robin sampling preserves smaller subject areas.
    result = []
    for i in range(max(map(len,groups.values()))):
        result.extend(groups[k][i] for k in sorted(groups) if i<len(groups[k]))
    return result[:10000]

if __name__ == "__main__":
    rows = prepare(sys.argv[1])
    if len(rows)!=10000:
        raise ValueError(len(rows))
    out = Path("data/local/catalog.csv")
    out.parent.mkdir(exist_ok=True,parents=True)
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.writer(f)
        w.writerow("isbn title author category summary copies publisher pub_date".split())
        w.writerows(rows)
    print(len(rows),len(set(r[2] for r in rows)),sum(r[5] for r in rows),Counter(r[3] for r in rows))
