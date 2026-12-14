"""北维机电自制件报价复核。Python 3.10+，离线分析只需标准库。"""
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import urlopen
import json, re, sqlite3, unicodedata, argparse

ROOT = Path(__file__).resolve().parent
URL = "https://csbidding.csair.cn/cms/nfhk/webfile/zbcg/zbgg/20260115/1196485032185692160.html"
PROJECT = "CZ2024017929"


def norm(s):
    return " ".join(unicodedata.normalize("NFKC",str(s)).split()).upper()


def cents(s):
    v = Decimal(str(s)) * 100
    if not v.is_finite() or v < 0 or v != v.to_integral_value():
        raise ValueError("金额必须非负且精确到分")
    return int(v)


class Notice(HTMLParser):
    """只取公开公告表格。表头、项目编号和披露合计都需匹配。"""
    def __init__(self):
        super().__init__()
        self.tables, self.text, self.cell = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr":
            self.tables[-1].append([])
        elif tag in ("td","th"):
            self.cell = []

    def handle_data(self, s):
        self.text.append(s)
        if self.cell is not None:
            self.cell.append(s)

    def handle_endtag(self, tag):
        if tag in ("td","th"):
            self.tables[-1][-1].append("".join(self.cell).strip())
            self.cell = None


def parse(html):
    p = Notice()
    p.feed(html)
    body = re.sub(r"\s+", "", "".join(p.text))
    totals = re.findall(r"总价限价合计为[：:]([\d,.]+)元", body)
    if PROJECT not in body or len(totals) != 1 or "沈阳北方飞机维修有限公司" not in body:
        raise ValueError("请检查项目编号、招标人和合计字段")
    header = ["名称","型号/件号","主要技术参数","预估数量","单价限价","总价限价"]
    tables = [t for t in p.tables if t and [norm(x) for x in t[0]] == header]
    if len(tables) != 1:
        raise ValueError("找不到唯一的项目明细表")
    rows = []
    for i, (name, pn, _, q, price, amount) in enumerate(tables[0][1:],1):
        rows.append(dict(row=i,name=name,pn=pn,qty=q,price=price,amount=amount))
    return dict(project=PROJECT, buyer="沈阳北方飞机维修有限公司", published="2026-01-15",
                source=URL, currency="CNY", tax="不含税", ceiling=totals[0].replace(",",""),rows=rows)


def validate(data):
    if data["project"] != PROJECT or data["tax"] != "不含税":
        raise ValueError("项目或税口径不匹配")
    rows, seen = [], set()
    for i, r in enumerate(data["rows"],1):
        name, pn = norm(r["name"]), norm(r["pn"])
        if not name or not pn or pn in seen or i != r["row"]:
            raise ValueError(f"第{i}行名称、件号或顺序异常")
        seen.add(pn)
        qty, cap, total = int(r["qty"]), cents(r["price"]), cents(r["amount"])
        if qty <= 0 or qty * cap != total:
            raise ValueError(f"第{i}行量价不符")
        rows.append(dict(row=i, name=name, pn=pn, qty=qty, cap=cap, total=total))
    if len(rows)!=31 or sum(r["total"] for r in rows) != cents(data["ceiling"]):
        raise ValueError("公告行数或合计变化，请先复核")
    return rows


def grouped(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["name"]].append(r)
    return groups


def priority(rows, k):
    """每条占一个名额，同名记录需成组复核。最大化首轮覆盖的预估限价。"""
    if not 0 <= k <= len(rows):
        raise ValueError("复核数量超出范围")
    dp = [(0,[]) for _ in range(k+1)]
    for block in grouped(rows).values():
        size = len(block)
        value = sum(r["total"] for r in block)
        for j in range(k, size-1, -1):
            prev, ids = dp[j-size]
            if prev + value > dp[j][0]:
                dp[j] = (prev+value, ids + [r["row"] for r in block])
    return dp[k][1]


def evaluate(rows):
    groups=grouped(rows)
    total=sum(x["total"] for x in rows)
    index={r["row"]:r for r in rows}
    def stats(ids):
        val=sum(index[i]["total"] for i in ids)
        cuts=[n for n,g in groups.items() if 0<sum(r["row"] in ids for r in g)<len(g)]
        return dict(ids=ids,cents=val,pct=round(100*val/total,2),split=cuts)
    plans={}
    for k in range(1,len(rows)+1):
        p={key:stats([x["row"] for x in sorted(rows,key=lambda r:(-r[key],r["row"]))[:k]])
           for key in ("qty","total")}
        p["group"]=stats(priority(rows,k))
        plans[k]=p
    duplicated={n:[r["row"] for r in g] for n,g in groups.items() if len(g)>1}
    lost=stats([i for ids in duplicated.values() for i in ids[1:]])
    return dict(duplicates=duplicated,drop=lost,total=total,plans=plans)


def check(rows, quotes):
    """模拟报价均为人民币不含税单价。报价缺失、重复、无法匹配或超限分别报告。"""
    by_pn={x["pn"]:x for x in rows}
    seen, errors=set(),[]
    for item in quotes:
        pn=norm(item["pn"])
        if pn not in by_pn:
            errors.append((pn,"未知件号"))
            continue
        if pn in seen:
            errors.append((pn,"重复报价"))
            continue
        seen.add(pn)
        price=item.get("price")
        if price is None or not str(price).strip():
            errors.append((pn,"漏报"))
        elif not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?",str(price).strip()):
            errors.append((pn,"格式异常"))
        elif cents(price)>by_pn[pn]["cap"]:
            errors.append((pn,"单价超限"))
        elif cents(price)==0:
            errors.append((pn,"零价待核"))
    return errors+[(pn,"漏报") for pn in sorted(set(by_pn)-seen)]


def main():
    import henan
    second=json.loads((ROOT/"henan.json").read_text("utf-8"))
    support=henan.validate_support(second)
    parser=argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true",help="重新核对官网，保留原快照")
    parser.add_argument("--henan",type=Path,help="河南公告的本地网页")
    parser.add_argument("--html",type=Path,help="用已下载的公告网页比对")
    parser.add_argument("--quotes",type=Path,help="不含税模拟报价的 JSON 数组")
    a=parser.parse_args()
    data=json.loads((ROOT/"notice.json").read_text(encoding="utf-8"))
    if a.fetch or a.html:
        raw=a.html.read_bytes() if a.html else urlopen(URL,timeout=30).read()
        new=parse(raw.decode("utf-8-sig"))
        if validate(new)!=validate(data):
            raise ValueError("原始明细变化，请核对差异后再更新")
        print("公告与快照的明细一致")
    if a.fetch or a.henan:
        raw=a.henan.read_bytes() if a.henan else urlopen(henan.URL,timeout=30).read()
        if henan.validate_support(henan.parse_support(raw.decode("utf-8-sig")))!=support:
            raise ValueError("河南公告明细变化")
        print("河南 136 行与快照一致")
    rows=validate(data)
    out=ROOT/"output"
    out.mkdir(exist_ok=True)
    if a.quotes:
        print(check(rows,json.loads(a.quotes.read_text("utf-8-sig"))))
    report=evaluate(rows)
    db=sqlite3.connect(":memory:")
    db.executescript((ROOT/"audit.sql").read_text("utf-8"))
    db.execute("INSERT INTO project VALUES(?,?,?,?,?,?,?)",(PROJECT,data["buyer"],data["published"],data["source"],report["total"],"不含税","逐项核价"))
    db.execute("INSERT INTO project VALUES(?,?,?,?,?,?,?)",(henan.PID,second["buyer"],second["published"],second["source"],cents(second["ceiling"]),"含税","统一折扣"))
    db.executemany("INSERT INTO tools VALUES(?,?,?,?,?,?,?)",[(henan.PID,r["row"],r["name"],r["unit"],r["qty"],r["cap"],r["total"]) for r in support])
    db.executemany("INSERT INTO item VALUES(?,?,?,?,?,?,?)",
                   [(PROJECT,r["row"],r["name"],r["pn"],r["qty"],r["cap"],r["total"]) for r in rows])
    db.commit()
    assert db.execute("SELECT sum(omitted) FROM collisions").fetchone()[0]==report["drop"]["cents"]
    with sqlite3.connect(out/"project.sqlite") as f:
        db.backup(f)
    f.close()
    db.close()
    payload=json.dumps(dict(henan=dict(rows=support,url=henan.URL,project=henan.PID,total=cents(second["ceiling"]),buyer=second["buyer"]),project=PROJECT,buyer=data['buyer'],url=URL,rows=rows,**report),ensure_ascii=False,indent=2)
    (out/"results.json").write_text(payload,"utf-8")
    page=(ROOT/"template.html").read_text("utf-8").replace("__DATA__",payload.replace("<",r"\u003c"))
    (out/"报价复核演示.html").write_text(page,"utf-8")
    print("件号数",len(rows),"不含税预估限价",data["ceiling"],"按名称保留首行将漏掉",report["drop"]["cents"]/100)
    print("首轮五行",report["plans"][5])


if __name__ == "__main__":
    main()

