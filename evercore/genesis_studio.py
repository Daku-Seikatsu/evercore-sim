"""Local Genesis Studio using the existing authenticated loopback transport."""
import threading
import webbrowser
from .genesis import GenesisWorld,validate,number,shape
from .genesis_planner import plan,trial,balance,GenesisPlanError
from .genesis_native import NativePromptError
from .genesis_store import GenesisStore
from .genesis_lab import lab,validate_lab
from .genesis_architect import architect, extract_contract, validate_contract, ARCHITECT_SEEDS
from .prompt_world import validate_prompt,PromptWorldError
from .studio import make_server
from .storage import ConflictError

class GenesisStudio:
    def __init__(self,path):
        self.store=GenesisStore(path);self.lock=threading.RLock();self.world=None;self.revision=0
        self.running=False;self.job=None;self.error=""
        if self.store.path.exists():self.world,self.revision=self.store.load()
    def state(self):
        result={"revision":self.revision,"running":self.running,"job":self.job,"error":self.error,"world":None}
        if self.world:
            w=self.world
            # Bound observations: no massive change history over HTTP.
            result["world"]={"summary":w.summary(),"spec":w.spec,"map_seed":str(w.seed),"entities":list(w.entities.values()),
                             "events":[{k:v for k,v in e.items() if k!="changes"} for e in w.events[-60:]]}
        return result
    def advance(self,days):
        snapshot=self.world.snapshot()
        try:
            self.world.advance(days);self.revision=self.store.save(self.world,self.revision)
        except Exception:
            self.world=GenesisWorld.restore(snapshot);self.running=False;raise
    def tick(self):
        with self.lock:
            if self.running and self.world:
                try:self.advance(1)
                except Exception:self.error="Advance failed; reload the saved world.";self.running=False
    def dispatch(self,req):
        if not isinstance(req,dict):raise ValueError("Invalid request")
        fields={"state":"op","generate":"op prompt backend model seed","trial":"op pack seed days",
                "requirements":"op prompt model seed","architect":"op prompt contract model seed","balance":"op pack rule type target seed days","lab":"op pack seed seeds days","create":"op pack seed","step":"op revision days",
                "run":"op revision enabled","validate":"op pack"}
        op=req.get("op")
        if not isinstance(op,str) or op not in fields:raise ValueError("Unknown operation")
        shape(req,fields[op],"request")
        with self.lock:
            if op=="state":return self.state()
            if op=="validate":return {"pack":validate(req["pack"])}
            if op in ("generate","trial","balance","lab","requirements","architect"):
                if self.job and self.job["status"]=="pending":raise ValueError("A calculation is already running")
                if op in ("generate","requirements","architect") and self.world:raise ValueError("World already exists")
                seed=number(req["seed"],0,2**63-1,"seed")
                if op=="generate":
                    prompt,backend,model=req["prompt"],req["backend"],req["model"]
                    work=lambda:plan(prompt,backend,model,seed,timeout=300)
                elif op in ("requirements","architect"):
                    prompt=validate_prompt(req["prompt"]);model=req["model"]
                    number(seed,0,2**63-ARCHITECT_SEEDS,"first seed")
                    if op=="requirements":
                        work=lambda:extract_contract(prompt,model,seed,timeout=120)
                    else:
                        contract=validate_contract(req["contract"])
                        work=lambda:architect(prompt,contract,model,seed,timeout=120)
                else:
                    days=number(req["days"],1,20,"calculation days")
                    if op=="lab":
                        seeds=req["seeds"];pack=validate_lab(req["pack"],seed,seeds,days)
                        work=lambda:lab(pack,seed,seeds,days)
                    else:
                        pack=validate(req["pack"])
                        work=(lambda:trial(pack,seed,days)) if op=="trial" else (lambda:balance(pack,req["rule"],req["type"],req["target"],seed,days))
                self.job={"status":"pending","op":op}
                def worker():
                    try:result={"status":"ready","op":op,"result":work()}
                    except NativePromptError as exc:
                        result={"status":"error","op":op,"error":str(exc)}
                    except GenesisPlanError as exc:
                        result={"status":"error","op":op,"error":exc.public_message}
                    except PromptWorldError:
                        result={"status":"error","op":op,"error":"Local model or description unavailable/invalid. Check the model or choose Built-in guided."}
                    except Exception:result={"status":"error","op":op,"error":"Calculation failed; check pack, local model or workload."}
                    with self.lock:self.job=result
                threading.Thread(target=worker,daemon=True).start();return self.state()
            if op=="create":
                if self.world or (self.job and self.job["status"]=="pending"):raise ValueError("World already exists or calculation pending")
                w=GenesisWorld(req["pack"],req["seed"]);self.revision=self.store.create(w);self.world=w;return self.state()
            if not self.world or type(req["revision"]) is not int or req["revision"]!=self.revision:raise ConflictError("Stale revision")
            if op=="step":self.running=False;self.advance(number(req["days"],1,10,"days"))
            if op=="run":
                if type(req["enabled"]) is not bool:raise ValueError("Expected boolean")
                self.running=req["enabled"]
            return self.state()

def launch(path,port):
    studio=GenesisStudio(path)
    with make_server(studio,port,genesis=True) as server:
        stop=threading.Event()
        def loop():
            while not stop.wait(1):studio.tick()
        worker=threading.Thread(target=loop,daemon=True);worker.start()
        url=f"http://127.0.0.1:{server.server_port}/"
        print(f"Genesis Studio: {url} (Ctrl+C to stop)",flush=True);webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:stop.set();worker.join()
