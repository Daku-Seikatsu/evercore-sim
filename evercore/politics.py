"""Opt-in deterministic faction affiliation and peaceful treaty simulation.

Political state is reproduced from bounded, typed transition events on restore.
The simulation never executes authored expressions or accepts external code.
"""
class Politics:
    def __init__(self,spec,ntowns):
        self.factions={f.key:f for f in spec.factions}
        self.seats={f.seat:f.key for f in spec.factions}
        self.membership={i:"" for i in range(1,ntowns+1)}
        for f in spec.factions:
            for town in f.members:self.membership[town]=f.key
        self.treaties=set()
        self.affiliation_events={}
        self.treaty_events={}

    def snapshot(self):
        return {"membership":{str(i):k for i,k in self.membership.items()},
                "treaties":[list(pair) for pair in sorted(self.treaties)]}

    def members(self,key):
        return [i for i,k in self.membership.items() if k==key]

    def _affiliation(self,town,target):
        if town not in self.membership or town in self.seats or target not in self.factions.keys() | {""} or self.membership[town]==target:
            raise ValueError("Invalid political affiliation")
        self.membership[town]=target

    def _treaty(self,pair,active):
        a,b=pair
        if a>=b or a not in self.factions or b not in self.factions or (pair in self.treaties)==active:
            raise ValueError("Invalid treaty transition")
        if active:self.treaties.add(pair)
        else:self.treaties.remove(pair)

    def affiliate(self,w,town,target):
        from .rules import integer
        integer(town,1,len(w.towns),"town")
        if not isinstance(target,str):raise ValueError("Invalid faction")
        old=self.membership[town]
        if town in self.seats or target not in self.factions.keys() | {""} or old==target:raise ValueError("Invalid political affiliation")
        eid=w._emit("faction_affiliation",town,causes=(self.affiliation_events.get(town,0),),summary=f"{old or '-'} > {target or '-'}")
        self._affiliation(town,target)
        self.affiliation_events[town]=eid
        return eid

    def treaty(self,w,left,right,active):
        if not isinstance(left,str) or not isinstance(right,str) or type(active) is not bool:raise ValueError("Invalid treaty")
        pair=tuple(sorted((left,right)))
        a,b=pair
        if a>=b or a not in self.factions or b not in self.factions or (pair in self.treaties)==active:raise ValueError("Invalid treaty transition")
        eid=w._emit("faction_treaty",self.factions[a].seat,causes=(self.treaty_events.get(pair,0),),summary=f"{a} {b} {'open' if active else 'closed'}")
        self._treaty(pair,active)
        self.treaty_events[pair]=eid
        return eid

    def action(self,w,command):
        if not isinstance(command,dict):raise ValueError("Invalid political action")
        if command.get("op")=="affiliate" and set(command)=={"op","town","faction"}:
            return {"event":self.affiliate(w,command["town"],command["faction"])}
        if command.get("op")=="treaty" and set(command)=={"op","left","right","active"}:
            return {"event":self.treaty(w,command["left"],command["right"],command["active"])}
        raise ValueError("Unknown political action")

    def tick(self,w,state):
        # Review affiliations every 30 days. A non-seat town short of a reserve
        # may join an alternative seat with available aid in the same resource.
        if w.day%30==0:
            for town,current in sorted(self.membership.items()):
                if town in self.seats:continue
                old=self.factions.get(current)
                if old and old.aid and state.stock[old.seat][old.levy_resource]>old.reserve:continue
                candidates=[]
                for key,f in self.factions.items():
                    if key==current or not f.aid or (old and old.levy_resource!=f.levy_resource):continue
                    resource=f.levy_resource
                    need=max(0,f.reserve-state.stock[town][resource])
                    available=max(0,state.stock[f.seat][resource]-f.reserve)
                    if need and available:candidates.append((min(need,available,f.aid),key))
                if candidates:self.affiliate(w,town,sorted(candidates,key=lambda item:(-item[0],item[1]))[0][1])
        # A reciprocal treaty enables periodic resource aid between seats.
        for a,b in sorted(self.treaties):
            left,right=self.factions[a],self.factions[b]
            if not left.aid or not right.aid or left.levy_resource!=right.levy_resource:continue
            if w.day%max(left.interval,right.interval):continue
            r=left.levy_resource
            for donor,target in ((left,right),(right,left)):
                amount=min(donor.aid,max(0,state.stock[donor.seat][r]-donor.reserve),
                           max(0,target.reserve-state.stock[target.seat][r]))
                if amount:state.transfer(w,donor.seat,target.seat,r,amount,"treaty_aid",causes=(self.treaty_events[(a,b)],))

    @classmethod
    def restore(cls,w,raw):
        state=cls(w.scenario.systems,len(w.towns))
        for e in w.events:
            if e.kind=="faction_affiliation":
                parts=e.summary.split(" > ")
                expected=state.affiliation_events.get(e.town)
                if len(parts)!=2 or (parts[0] if parts[0]!="-" else "")!=state.membership.get(e.town) or tuple(e.causes)!=((expected,) if expected else ()) or e.actors or e.quest:
                    raise ValueError("Invalid affiliation event")
                state._affiliation(e.town,parts[1] if parts[1]!="-" else "")
                state.affiliation_events[e.town]=e.id
            elif e.kind=="faction_treaty":
                parts=e.summary.split(" ")
                if len(parts)!=3 or parts[0] not in state.factions or e.town!=state.factions[parts[0]].seat or parts[2] not in ("open","closed"):
                    raise ValueError("Invalid treaty event")
                expected=state.treaty_events.get(tuple(parts[:2]))
                if tuple(e.causes)!=((expected,) if expected else ()) or e.actors or e.quest:raise ValueError("Invalid treaty causes")
                state._treaty(tuple(parts[:2]),parts[2]=="open")
                state.treaty_events[tuple(parts[:2])]=e.id
        if raw!=state.snapshot():raise ValueError("Invalid political snapshot")
        return state
