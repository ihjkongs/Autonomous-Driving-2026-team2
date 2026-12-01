import sqlite3, struct, json, statistics, bisect
from pathlib import Path
from collections import Counter
from datetime import datetime
from datetime import timezone, timedelta
class Reader:
    def __init__(self,b):
        assert b[:2]==b'\x00\x01', b[:4]
        self.b=b; self.pos=4
    def get(self,fmt,alignment):
        self.pos += (-(self.pos-4))%alignment
        v=struct.unpack_from('<'+fmt,self.b,self.pos)[0]
        self.pos+=struct.calcsize(fmt)
        return v
    def i(self): return self.get('i',4)
    def u(self): return self.get('I',4)
    def f(self): return self.get('f',4)
    def d(self): return self.get('d',8)
    def byte(self): return self.get('B',1)
    def s(self):
        n=self.u(); b=self.b[self.pos:self.pos+n]; self.pos+=n
        return b.rstrip(b'\0').decode('utf8')
    def header(self): return dict(sec=self.i(),nanosec=self.u(),frame=self.s())
    def finish(self):
        assert 0 <= len(self.b)-self.pos <= 3 and not any(self.b[self.pos:]), (self.pos,len(self.b))
