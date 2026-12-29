"""Schema 5 terrain, deterministic pathfinding, integration and save safety."""
from copy import deepcopy
from pathlib import Path
import tempfile
import time
import unittest

from evercore.genesis import GenesisWorld, navigable_world, autonomous_minds, validate
from evercore.genesis_navigation import Navigation, navigation_work, MAX_NAV_WORK
from evercore.genesis_native import compile_native
from evercore.genesis_planner import entity, attr, group, rule, effect
from evercore.genesis_studio import GenesisStudio
from evercore.storage import ConflictError


def circuit(blocked=None, roads=None, radius=16):
    pack={"schema":1,"name":"Courier detour","width":8,"height":7,"capacity":12,
          "types":[entity("courier","Courier",attr("grain",0,max=20)),entity("depot","Depot",attr("grain",20,max=20))],
          "groups":[group("courier",1,1,3),group("depot",1,5,3)],
          "rules":[rule("travel","Travel to depot","courier",[effect("approach")],target="depot",radius=radius,priority=90),
                   rule("collect","Collect grain","courier",[effect("transfer","grain",2,side="target")],target="depot",radius=0,priority=80)]}
    pack=navigable_world(pack)
    pack["terrain"]={"blocked":blocked if blocked is not None else [[3,2],[3,3],[3,4]],"roads":roads if roads is not None else []}
    return validate(pack)


class NavigationTests(unittest.TestCase):
    def test_detour_traverses_cardinal_cells_and_conserves_stock(self):
        w=GenesisWorld(circuit(),42)
        previous=(1,3);positions=[previous]
        w.advance_hours(2)
        profile=w.mind_view(1)
        self.assertEqual(profile["route"]["status"],"reachable")
        route=profile["route"]["cells"]
        self.assertEqual(len(route),8) # one of eight steps completed
        self.assertEqual(route[-1],[5,3])
        previous=(w.entities[1]["x"],w.entities[1]["y"]);positions.append(previous)
        for _ in range(7):
            w.advance_hours(2);p=(w.entities[1]["x"],w.entities[1]["y"])
            self.assertEqual(abs(p[0]-previous[0])+abs(p[1]-previous[1]),1)
            self.assertTrue(w.navigation.passable(p));positions.append(p);previous=p
        self.assertEqual(previous,(5,3))
        self.assertTrue(any(y!=3 for x,y in positions))
        self.assertEqual(w.mind_view(1)["route"],{"status":"arrived","cells":[[5,3]]})
        w.advance_hours(8)
        self.assertEqual(w.entities[1]["attrs"]["grain"],2)
        self.assertEqual(sum(e["attrs"]["grain"] for e in w.entities.values()),20)
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())

    def test_disconnected_target_and_reachable_alternative(self):
        p=circuit([[3,y] for y in range(7)])
        w=GenesisWorld(p);w.advance_hours(2)
        self.assertEqual((w.entities[1]["x"],w.entities[1]["y"]),(1,3))
        self.assertEqual(w.mind_view(1)["goal"]["status"],"blocked")
        self.assertEqual(w.mind_view(1)["route"],{"status":"blocked","cells":[]})
        # The disconnected target is physically closer, but a farther reachable depot wins.
        p["groups"].append(group("depot",1,0,6))
        p["groups"][1]["x"]=4
        w=GenesisWorld(p);w.advance_hours(2)
        self.assertEqual(w.mind_view(1)["goal"]["target"],3)
        self.assertEqual(w.mind_view(1)["route"]["status"],"reachable")
        self.assertEqual(w.mind_view(1)["route"]["cells"][-1],[0,6])

    def test_radius_and_road_tie(self):
        p=circuit(radius=5)
        w=GenesisWorld(p);w.advance_hours(2)
        self.assertEqual(w.mind_view(1)["goal"]["status"],"blocked")
        p=circuit([],[[1,4],[2,4],[3,4],[4,4],[5,4]])
        nav=Navigation(p)
        path=nav.route((1,3),(5,4),5)
        self.assertEqual(path,[(1,3),(1,4),(2,4),(3,4),(4,4),(5,4)])
        self.assertEqual(nav.route((1,3),(5,4),4),[])
        self.assertEqual(len(nav.search((1,3),2)[0]),12)  # edge clips diamond

    def test_wander_disperse_and_mixed_rules_respect_terrain(self):
        p=circuit([[2,3],[0,3],[1,2],[1,4]])
        p["rules"]=[rule("walk","Wander","courier",[effect("wander")],priority=50),
                    rule("scatter","Disperse","courier",[effect("disperse")],priority=60),
                    rule("mixed","Attempt and work","courier",[effect("approach"),effect("add","grain",1)],target="depot",radius=16,priority=90)]
        p["groups"][0]["count"]=2
        # Schedules explicitly track these new pure movement rules.
        p["clock"]={"movement":[{"rule":"walk","hours":2,"start":0,"end":23},{"rule":"scatter","hours":2,"start":0,"end":23}],"daily":[]}
        p["activities"]=[]
        w=GenesisWorld(validate(p));w.advance(2)
        for n in (1,2):
            self.assertEqual((w.entities[n]["x"],w.entities[n]["y"]),(1,3))
            self.assertEqual(w.entities[n]["attrs"]["grain"],2) # mixed non-movement effects not suppressed
        self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())

    def test_seeded_generation_validates_and_preserves_existing_pack(self):
        for name in ("World War VI","Zombie outbreak","Farming village","Crystal workshop"):
            p=autonomous_minds(compile_native(name)[0]);before=deepcopy(p)
            a=navigable_world(p,42);b=navigable_world(p,43)
            self.assertEqual(p,before)
            self.assertEqual(a,navigable_world(p,42))
            self.assertNotEqual(a["terrain"],b["terrain"])
            self.assertLessEqual(navigation_work(a),MAX_NAV_WORK)
            w=GenesisWorld(a);w.advance(2)
            self.assertTrue(w.events)
            self.assertTrue(all(w.navigation.passable((e["x"],e["y"])) for e in w.entities.values()))
            self.assertEqual(w.digest(),GenesisWorld.restore(w.snapshot()).digest())
            if name=="Crystal workshop":self.assertEqual(sum(e["attrs"]["charge"] for e in w.entities.values()),20)
        with self.assertRaises(ValueError):navigable_world(a)

    def test_navigation_work_bounds(self):
        from evercore.genesis_lab import validate_lab
        p=circuit([],[]);p.update(width=64,height=64,capacity=100)
        p["clock"]["movement"][0]["hours"]=1
        with self.assertRaisesRegex(ValueError,"Navigation work budget"):
            validate(p)
        p["clock"]["movement"][0]["hours"]=2
        p=validate(p)
        with self.assertRaisesRegex(ValueError,"Lab navigation budget"):
            validate_lab(p,42,3,20)

    def test_invalid_terrain_and_restore(self):
        p=circuit()
        for change in (
            lambda s:s["terrain"]["blocked"].append([1,3]),
            lambda s:s["terrain"]["blocked"].append([3,3]),
            lambda s:s["terrain"]["blocked"].append([True,1]),
            lambda s:s["terrain"]["blocked"].append([8,1]),
            lambda s:s["terrain"]["roads"].append([3,3]),
            lambda s:s["terrain"].update(extra=[])):
            invalid=deepcopy(p);change(invalid)
            with self.assertRaises(ValueError):validate(invalid)
        w=GenesisWorld(p);w.advance_hours(2);snapshot=w.snapshot()
        for change in (lambda s:s["entities"][0].update(x=3,y=3),
                       lambda s:s.update(format="evercore-genesis-4"),
                       lambda s:s["events"][0]["changes"][0]["after"].update(x=3,y=3)):
            invalid=deepcopy(snapshot);change(invalid)
            with self.assertRaises(ValueError):GenesisWorld.restore(invalid)

    def test_studio_route_revision_and_native_generation(self):
        with tempfile.TemporaryDirectory() as folder:
            s=GenesisStudio(Path(folder)/"world.db")
            p=circuit();state=s.dispatch({"op":"create","pack":p,"seed":42})
            for _ in range(2):state=s.dispatch({"op":"step_hour","revision":state["revision"]})
            req={"op":"mind","entity":1,"revision":state["revision"]}
            info=s.dispatch(req)["mind"];self.assertEqual(info["route"]["status"],"reachable")
            self.assertEqual(GenesisStudio(s.store.path).dispatch(req)["mind"],info)
            self.assertNotIn("route",state["world"]["minds"][0])
            self.assertEqual(state["world"]["movement_steps"],[{"event":1,"entity":1,"from":[1,3],"to":[2,3]}])
            with self.assertRaises(ConflictError):s.dispatch({**req,"revision":0})
            new=GenesisStudio(Path(folder)/"new.db")
            new.dispatch({"op":"generate","prompt":"Crystal workshop","backend":"native","model":"unused","seed":42,"clock":"navigation"})
            deadline=time.monotonic()+15
            while new.state()["job"]["status"]=="pending" and time.monotonic()<deadline:time.sleep(.01)
            job=new.state()["job"];self.assertEqual(job["status"],"ready",job)
            self.assertEqual(job["result"]["pack"]["schema"],5)
