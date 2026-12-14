"""河南基地案例。明细表不设独立件号列，保留公告序号和单位。"""
import re
from decimal import Decimal, ROUND_DOWN
URL="https://csbidding.csair.cn/cms/nfhk/webfile/fzbcg/cggg/20250909/1150113432427560960.html"
PID="CZ2024017367"


def parse_support(html):
    from analyze import Notice,norm
    p=Notice()
    p.feed(html)
    body=re.sub(r"\s+","","".join(p.text))
    if PID not in body or "统一折扣" not in body or "含税价" not in body:
        raise ValueError("公告或规则变化")
    tabs=[t for t in p.tables if t and [norm(x) for x in t[0]][:7]==
          ["序号","名称","单位","预估数量","规格参数","单价限价(含税,元)","总价限价(含税,元)"]]
    if len(tabs)!=1 or '万元' not in p.tables[0][0][3]:
        raise ValueError("明细表头或项目金额单位变化")
    rows=[dict(row=int(i),name=name,unit=unit,qty=q,price=price,amount=amount)
          for i,name,unit,q,_,price,amount,_ in tabs[0][1:]]
    return dict(project=PID,buyer="中国南方航空股份有限公司工程技术分公司河南基地",
                published="2025-09-09",source=URL,currency="CNY",tax="含税",
                ceiling=str(Decimal(p.tables[0][1][3])*10000),rows=rows)


def validate_support(data):
    from analyze import norm,cents
    if data["project"]!=PID or data["tax"]!="含税":
        raise ValueError("项目或税口径错误")
    out=[]
    for i,r in enumerate(data["rows"],1):
        q=int(r["qty"])
        cap=cents(r["price"])
        val=cents(r["amount"])
        if i!=r["row"] or not norm(r["name"]) or not norm(r["unit"]) or q<=0 or q*cap!=val:
            raise ValueError(f"河南第{i}行校验失败")
        out.append(dict(row=i,name=norm(r["name"]),unit=norm(r["unit"]),qty=q,cap=cap,total=val))
    if len(out)!=136 or sum(x["total"] for x in out)!=cents(data["ceiling"]):
        raise ValueError("行数或限价不符")
    return out


def rate(amount_in_cents, value):
    """输入百分数。先核对原值范围，再截至一位。按总上限做等比例情景测算。"""
    s=str(value).strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",s) or not 0<=Decimal(s)<=100:
        raise ValueError("仅接收一个 0 至 100 的百分数")
    r=Decimal(s).quantize(Decimal("0.1"),rounding=ROUND_DOWN)
    return str(r),str(Decimal(amount_in_cents)*r/10000)

