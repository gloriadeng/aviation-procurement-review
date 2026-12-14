import json,unittest,itertools,copy
from decimal import Decimal
import analyze as a
import henan as b


class Cases(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((a.ROOT/"notice.json").read_text("utf8"))
        self.h=json.loads((a.ROOT/"henan.json").read_text("utf8"))
        self.rows=a.validate(self.data)
        self.q=[{"pn":r["pn"],"price":r["price"]} for r in self.data["rows"]]

    def test_167(self):
        self.assertEqual(len(self.rows)+len(b.validate_support(self.h)),167)

    def test_caps(self):
        self.assertEqual(sum(r["total"] for r in self.rows),330013250)
        self.assertEqual(sum(r["total"] for r in b.validate_support(self.h)),45000000)

    def test_mismatch(self):
        self.data["rows"][0]["price"]="88.01"
        with self.assertRaises(ValueError): a.validate(self.data)

    def test_identity(self):
        self.data["rows"][0]["pn"]=self.data["rows"][2]["pn"]
        with self.assertRaises(ValueError): a.validate(self.data)

    def test_drop(self):
        lost=a.evaluate(self.rows)["drop"]
        self.assertEqual(lost["ids"],[5,12,14])
        self.assertEqual(lost["cents"],56865215)

    def test_ceiling_allowed(self):
        self.assertEqual(a.check(self.rows,self.q),[])

    def test_one_cent(self):
        self.q[13]["price"]="2011.14"
        self.assertEqual(a.check(self.rows,self.q),[("8306-01-1400-01","单价超限")])

    def test_missing(self):
        del self.q[4]
        self.assertEqual(a.check(self.rows,self.q),[("432004031","漏报")])

    def test_bad_keys(self):
        self.q.extend([self.q[0],{"pn":"unknown"}])
        self.assertEqual(len(a.check(self.rows,self.q)),2)

    def test_rate(self):
        r,total=b.rate(45000000,"97.59")
        self.assertEqual(r,"97.5")
        self.assertEqual(Decimal(total),438750)

    def test_boundaries(self):
        for n in [0,100]:
            self.assertEqual(float(b.rate(45000000,n)[0]),n)
        for n in ["", "100.01","-1","97,95"]:
            with self.assertRaises(ValueError): b.rate(45000000,n)

    def test_tax(self):
        self.h["tax"]="不含税"
        with self.assertRaises(ValueError): b.validate_support(self.h)

    def test_all_k(self):
        groups=list(a.grouped(self.rows).values())
        for k in range(32):
            ids=a.priority(self.rows,k)
            self.assertLessEqual(len(ids),k)
            for g in groups:
                self.assertIn(sum(x["row"] in ids for x in g),(0,len(g)))

    def test_independent_optimum(self):
        # 独立验证：枚举三个同名组的全部组合，再用金额最高的单行填满剩余名额。
        gs=list(a.grouped(self.rows).values())
        pairs=[g for g in gs if len(g)>1]
        singles=sorted([g[0]["total"] for g in gs if len(g)==1],reverse=True)
        for k in range(1,32):
            best=0
            for take in itertools.product([0,1],repeat=len(pairs)):
                inc=[r for flag,g in zip(take,pairs) if flag for r in g]
                if len(inc)<=k:
                    best=max(best,sum(r["total"] for r in inc)+sum(singles[:k-len(inc)]))
            self.assertEqual(best,sum(self.rows[i-1]["total"] for i in a.priority(self.rows,k)))


if __name__=="__main__":
    unittest.main()

