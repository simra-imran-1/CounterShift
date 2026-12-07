"""Seeded, delayed-reaction controllers used as repeatable player subjects."""
from __future__ import annotations
from countershift.core.rng import Rng
from countershift.entities.intent import Intent

def _unit(x,y):
    n=(x*x+y*y)**.5; return (x/n,y/n) if n else (0.0,0.0)
def _to_boss(w): return _unit(w.boss.pos[0]-w.player.pos[0],w.boss.pos[1]-w.player.pos[1])
def _dist(w): return ((w.player.pos[0]-w.boss.pos[0])**2+(w.player.pos[1]-w.boss.pos[1])**2)**.5

class BotController:
    name, archetype = "bot", "balanced"
    def __init__(self,rng,*,reaction_delay=.22,aim_noise=.08):
        self.rng,self.reaction_delay,self.aim_noise=rng,reaction_delay,aim_noise; self._view=None; self._wait=0.0
    def reset(self,w): self._view,self._wait=w,self.reaction_delay
    def poll(self,dt,w):
        if self._view is None:self.reset(w)
        self._wait-=dt
        if self._wait<=0:self._view,self._wait=w,self.reaction_delay
        return self._policy(self._view)
    def _policy(self,w): return Intent()
    def describe(self): return {"name":self.name,"archetype":self.archetype,"reaction_delay":self.reaction_delay,"aim_noise":self.aim_noise}

class RusherBot(BotController):
    name,archetype="rusher","berserker"
    def _policy(self,w):
        d=_to_boss(w); return Intent(d,d,_dist(w)<115,w.boss.telegraph_active and self.rng.chance(.25))

class KiterBot(BotController):
    name,archetype="kiter","opportunist"
    def reset(self,w): super().reset(w); self.state="kite"; self.timer=0.; self._side=1.; self.greedy=.2
    def _policy(self,w):
        dt=1/60; self.timer-=dt; d=_to_boss(w); distance=_dist(w)
        if self.state=="kite" and (w.boss.is_vulnerable or self.timer<=0): self.state="commit"; self.timer=.35
        elif self.state=="commit" and distance<115: self.state="strike"; self.timer=.15
        elif self.state=="strike": self.state="retreat"; self.timer=.85
        elif self.state=="retreat" and self.timer<=0: self.state="kite"; self.timer=self.rng.uniform(1.0,2.0)
        if self.state in ("commit","strike"): move=d
        elif self.state=="retreat": move=(-d[0]-.35*d[1]*self._side,-d[1]+.35*d[0]*self._side)
        else: move=(-d[1]*self._side,d[0]*self._side) if 160<distance<300 else ((-d[0],-d[1]) if distance<160 else d)
        attack=self.state=="strike" or (self.state=="commit" and self.rng.chance(.1))
        dodge=w.boss.telegraph_active and self.rng.chance(.7)
        return Intent(_unit(*move),d,attack,dodge)

class CamperBot(BotController):
    name,archetype="camper","turtle"
    def _policy(self,w):
        d=_to_boss(w); distance=_dist(w); return Intent((-d[0],-d[1]) if distance<220 else (0,0),d,distance<115 and self.rng.chance(.35),w.boss.telegraph_active and self.rng.chance(.9))

class RandomMoverBot(BotController):
    name,archetype="random","random"
    def reset(self,w): super().reset(w); self._move=(0.,0.); self._epoch=0.
    def _policy(self,w):
        self._epoch-=1/60
        if self._epoch<=0:self._epoch=self.rng.uniform(.5,1.5); self._move=_unit(self.rng.uniform(-1,1),self.rng.uniform(-1,1)) if self.rng.chance(.85) else (0.,0.)
        return Intent(self._move,_to_boss(w),self.rng.chance(.15),self.rng.chance(.03) and w.boss.telegraph_active)

class BlendedBot(BotController):
    name,archetype="blended","balanced"
    def __init__(self,rng,a,b,alpha): super().__init__(rng); self.a,self.b,self.alpha=a,b,alpha; self.choice=a; self._epoch=0
    def reset(self,w): super().reset(w); self.a.reset(w); self.b.reset(w); self._epoch=0
    def _policy(self,w):
        self._epoch-=1/60
        a=self.a.poll(0,w); b=self.b.poll(0,w)
        if self._epoch<=0:self._epoch=self.rng.uniform(.5,1.5); self.choice=b if self.rng.chance(self.alpha) else a
        return self.choice
    def describe(self):
        d=super().describe(); d.update({"components":[self.a.name,self.b.name],"alpha":self.alpha}); return d

class NoisyHumanBot(KiterBot):
    name,archetype="noisy_human","balanced"
    def __init__(self,rng,**kw): super().__init__(rng,reaction_delay=.26,aim_noise=.14,**kw)

class BotFactory:
    @staticmethod
    def build(kind,rng,cfg=None):
        if kind=="rusher": return RusherBot(rng.fork("rusher"))
        if kind=="kiter": return KiterBot(rng.fork("kiter"))
        if kind=="camper": return CamperBot(rng.fork("camper"))
        if kind in ("random","random_mover"): return RandomMoverBot(rng.fork("random"))
        if kind=="noisy_human": return NoisyHumanBot(rng.fork("human"))
        if kind=="blended": return BlendedBot(rng,RusherBot(rng.fork("a")),KiterBot(rng.fork("b")),.5)
        raise ValueError(f"unknown bot kind: {kind}")
