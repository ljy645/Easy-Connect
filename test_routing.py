import unittest
from routing import Task,expand,inherited,sample


class Routing(unittest.TestCase):
    def setUp(self):
        self.tree={1:Task("Parent.exe",r"C:\suite\Parent.exe",0,10),
                   2:Task("Helper.exe",r"C:\suite\Helper.exe",1,11),
                   3:Task("Worker.exe",r"C:\suite\Worker.exe",2,12),
                   4:Task("Worker.exe",r"C:\other\Worker.exe",0,13)}
        self.rows=[["DOMAIN-SUFFIX","test.com","DIRECT"],["PROCESS-NAME","Parent.exe","PROXY"]]

    def test_priority(self):
        children=inherited(self.tree,self.rows)
        self.assertEqual(len(children),2)
        self.assertEqual(expand(self.rows,children)[:2],self.rows)
        self.rows.append(["PROCESS-NAME","helper.exe","REJECT"])
        self.assertEqual(list(inherited(self.tree,self.rows).values()),
                         [(self.tree[3].path,"helper.exe","REJECT")])
        self.assertFalse(inherited(self.tree,[]))

    def test_shared_path(self):
        self.tree[5]=Task("Worker.exe",self.tree[3].path,0,15)
        self.assertEqual(len(inherited(self.tree,self.rows)),1)
        self.tree[1]=Task("Parent.exe",r"C:\suite\Parent.exe",0,20)
        self.assertFalse(inherited(self.tree,self.rows))

    def test_stats(self):
        connections=[{"metadata":{"process":self.tree[i].name,"processPath":self.tree[i].path},
                      "chains":chain,"id":str(i),"upload":40,"download":230}
                     for i,chain in [(1,["DIRECT"]),(2,["Node","Group"]),(4,["Node","Group"])]]
        children=inherited(self.tree,self.rows)
        prev,stats,_=sample(connections,{},2,children)
        self.assertEqual(stats["parent.exe"].label,"混合")
        self.assertEqual(stats["parent.exe"].down,0)
        for x in connections:
            x["download"]+=160
            x["upload"]+=10
        _,stats,_=sample(connections,prev,2,children)
        self.assertEqual(stats["parent.exe"].down,160)
        self.assertEqual(stats["parent.exe"].up,10)
        self.assertEqual(stats["helper.exe"].up,5)
        self.assertEqual(stats["parent.exe"].count,2)
        self.assertEqual(stats["parent.exe"].nodes,{"Node"})
        connections[0]["chains"]=["Other","Group"]
        _,stats,_=sample(connections,prev,2,children)
        self.assertEqual(stats["parent.exe"].nodes,{"Node","Other"})
        _,stats,_=sample([],prev,2,children)
        self.assertFalse(stats)
