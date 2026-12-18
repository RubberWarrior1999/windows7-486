from common import *
import timer_dual as dual
from unicorn.x86_const import *
class DualPit:
    def __init__(self,owned=False,mode=3,null=0):
        self.ticks=0;self.step=17;self.reload0=dual.HAL_RELOAD if owned else 65536
        self.mode=2 if owned else mode;self.origin0=113;self.origin2=0;self.pending=None;self.writes=[]
        self.queue={0x40:[],0x42:[]};self.speaker=0xae;self.initialized=False;self.null=null;self.latches=0
    def output(self,u,port,size,value,_):
        assert size==1
        if port in [0x42,0x61] or port==0x43 and value in [0xb4,0xca]:
            assert not u.reg_read(UC_X86_REG_EFLAGS)&0x200
        if port==0x61:self.speaker=value
        elif port==0x43:
            if value==0xb4:self.pending=0x42;self.writes=[]
            elif value==0x34:self.pending=0x40;self.writes=[]
            else:
                assert value==0xca and self.initialized
                assert not self.queue[0x40] and not self.queue[0x42]
                self.ticks+=self.step;self.latches+=1
                phase0=(self.ticks-self.origin0)%self.reload0
                if self.mode==3:
                    half=self.reload0//2;count0=(self.reload0-2*(phase0%half))&65535
                    status0=0x36|(0x80 if phase0<half else 0)
                else:count0=self.reload0-phase0;status0=0xb4
                count2=dual.P2-(self.ticks-self.origin2)%dual.P2;status2=0xb4
                if self.null:self.null-=1;status2|=0x40
                self.queue[0x40]=[status0,count0&255,count0>>8&255]
                self.queue[0x42]=[status2,count2&255,count2>>8&255]
        elif port in [0x40,0x42]:
            assert self.pending==port;self.writes.append(value)
            if len(self.writes)==2:
                number=self.writes[0]|self.writes[1]<<8
                if port==0x42:assert number==dual.P2;self.initialized=True;self.origin2=self.ticks
                else:self.reload0=number or 65536;self.mode=2;self.origin0=self.ticks
                self.pending=None
        elif port in [0x20,0x21,0xa0,0xa1]:return
        else:raise AssertionError(('Unexpected out',hex(port),value))
    def input(self,u,port,size,_):
        assert size==1
        if port==0x61:return self.speaker
        if port in [0x20,0x21,0xa0,0xa1]:return 0xff
        assert port in self.queue and self.queue[port]
        assert not u.reg_read(UC_X86_REG_EFLAGS)&0x200
        return self.queue[port].pop(0)
class PhasePit(DualPit):
    def __init__(self,owned=False,mode=3,null=0,pattern=(0,)):
        super().__init__(owned,mode,null);self.pattern=pattern
    def output(self,u,port,size,value,unused):
        if port!=0x43 or value!=0xca:return super().output(u,port,size,value,unused)
        assert size==1 and self.initialized and not u.reg_read(UC_X86_REG_EFLAGS)&0x200
        assert not self.queue[0x40] and not self.queue[0x42]
        skew=self.pattern[self.latches%len(self.pattern)]
        self.ticks+=self.step;self.latches+=1
        phase=(self.ticks-self.origin0+skew)%self.reload0
        if self.mode==3:
            count=(self.reload0-2*(phase%(self.reload0//2)))&65535
            status=0x36|(0x80 if phase<self.reload0//2 else 0)
        else:count=self.reload0-phase;status=0xb4
        count2=dual.P2-(self.ticks-self.origin2)%dual.P2;status2=0xb4
        if self.null:self.null-=1;status2|=0x40
        self.queue[0x40]=[status,count&255,count>>8&255]
        self.queue[0x42]=[status2,count2&255,count2>>8&255]

class BoundaryPit(PhasePit):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.ambiguous_latches=0
    def output(self,u,port,size,value,unused):
        super().output(u,port,size,value,unused)
        if port==0x43 and value==0xca and self.mode==3:
            # Exactly the observed condition: count zero but OUT still has
            # the preceding half-cycle level. The next nonzero count is stable.
            if self.queue[0x40][1:]==[0,0]:
                self.queue[0x40][0]^=0x80;self.ambiguous_latches+=1
class BiasPit(BoundaryPit):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.peaks0=0;self.peaks2=0
        self.force0=None;self.force2=None;self.schedule=[]
    def output(self,u,port,size,value,unused):
        if port==0x43 and value==0xca and self.schedule:self.step=self.schedule.pop(0)
        super().output(u,port,size,value,unused)
        if port==0x43 and value==0xca:
            for portnum,bias,forced in [(0x40,self.mode==2,self.force0),(0x42,True,self.force2)]:
                q=self.queue[portnum];number=q[1]|q[2]<<8
                # Fast PIT mode-2 read_timer adds one; timer path clamps at65536.
                if bias:number=min(65536,(number or 65536)+1)
                if forced is not None:number=forced
                if portnum==0x40 and number==self.reload0+1:self.peaks0+=1
                if portnum==0x42 and number==65522:self.peaks2+=1
                q[1:]=[number&255,number>>8&255]
