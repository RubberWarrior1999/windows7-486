"""Offreg memory-only hive editor, restricted to this experiment's small files."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path

class Hive:
    def __init__(self,path,work_root,save_version=(6,1)):
        self.save_version=save_version
        self.root=Path(work_root).resolve(strict=True)
        path=Path(path).resolve()
        if not path.is_relative_to(self.root) or path.stat().st_size>64*1024*1024:
            raise ValueError('Expected a small local research hive')
        self.api=C.WinDLL('C:\\Windows\\System32\\offreg.dll')
        h=W.HANDLE;d=W.DWORD;p=C.POINTER
        signatures={
            'OROpenHive':([W.LPCWSTR,p(h)],d),'ORCloseHive':([h],d),'ORCloseKey':([h],d),
            'OROpenKey':([h,W.LPCWSTR,p(h)],d),
            'OREnumKey':([h,d,W.LPWSTR,p(d),W.LPWSTR,p(d),C.c_void_p],d),
            'ORGetValue':([h,W.LPCWSTR,W.LPCWSTR,p(d),C.c_void_p,p(d)],d),
            'ORCreateKey':([h,W.LPCWSTR,W.LPWSTR,d,C.c_void_p,p(h),p(d)],d),
            'ORSetValue':([h,W.LPCWSTR,d,C.c_void_p,d],d),
            'OREnumValue':([h,d,W.LPWSTR,p(d),p(d),C.c_void_p,p(d)],d),
            'ORDeleteValue':([h,W.LPCWSTR],d),'ORDeleteKey':([h,W.LPCWSTR],d),
            'ORSaveHive':([h,W.LPCWSTR,d,d],d)}
        for name,(args,result) in signatures.items():
            f=getattr(self.api,name);f.argtypes=args;f.restype=result
        self.h=h();self.check(self.api.OROpenHive(str(path),C.byref(self.h)))
    @staticmethod
    def check(status):
        if status:raise C.WinError(status)
    def children(self,path):
        h=W.HANDLE() if path else self.h
        if path:self.check(self.api.OROpenKey(self.h,path,C.byref(h)))
        try:
            result=[]
            for i in range(100000):
                name=C.create_unicode_buffer(1024);length=W.DWORD(len(name))
                status=self.api.OREnumKey(h,i,name,C.byref(length),None,None,None)
                if status==259:return result
                self.check(status);result.append(name.value)
            raise ValueError('Unexpectedly large hive key')
        finally:
            if path:self.check(self.api.ORCloseKey(h))
    def get(self,path,name):
        kind=W.DWORD();length=W.DWORD()
        self.check(self.api.ORGetValue(self.h,path,name,C.byref(kind),None,C.byref(length)))
        if length.value>1024*1024:raise ValueError('Unexpectedly large value')
        data=C.create_string_buffer(length.value)
        self.check(self.api.ORGetValue(self.h,path,name,C.byref(kind),data,C.byref(length)))
        return kind.value,data.raw[:length.value]
    def put(self,path,name,kind,data):
        h=W.HANDLE();self.check(self.api.ORCreateKey(self.h,path,None,0,None,C.byref(h),None))
        try:self.check(self.api.ORSetValue(h,name,kind,C.create_string_buffer(data),len(data)))
        finally:self.check(self.api.ORCloseKey(h))
    def values(self,path):
        h=W.HANDLE() if path else self.h
        if path:self.check(self.api.OROpenKey(self.h,path,C.byref(h)))
        try:
            result={}
            for index in range(100000):
                name=C.create_unicode_buffer(32768);length=W.DWORD(len(name));kind=W.DWORD();size=W.DWORD()
                status=self.api.OREnumValue(h,index,name,C.byref(length),C.byref(kind),None,C.byref(size))
                if status==259:return result
                if status not in (0,234):self.check(status)
                if size.value>1024*1024:raise ValueError('Unexpectedly large registry value')
                data=C.create_string_buffer(size.value);length=W.DWORD(len(name))
                self.check(self.api.OREnumValue(h,index,name,C.byref(length),C.byref(kind),data,C.byref(size)))
                result[name.value]=(kind.value,data.raw[:size.value])
            raise ValueError('Too many registry values')
        finally:
            if path:self.check(self.api.ORCloseKey(h))
    def delete_value(self,path,name):
        h=W.HANDLE();self.check(self.api.OROpenKey(self.h,path,C.byref(h)))
        try:self.check(self.api.ORDeleteValue(h,name))
        finally:self.check(self.api.ORCloseKey(h))
    def delete_key(self,path):self.check(self.api.ORDeleteKey(self.h,path))
    def create_key(self,path):
        h=W.HANDLE();self.check(self.api.ORCreateKey(self.h,path,None,0,None,C.byref(h),None));self.check(self.api.ORCloseKey(h))
    def save(self,path):
        path=Path(path).resolve()
        if not path.is_relative_to(self.root) or path.exists():raise ValueError('Guest candidate directory required')
        self.check(self.api.ORSaveHive(self.h,str(path),*self.save_version))
    def snapshot(self):
        objects={}
        for guid in self.children('Objects'):
            desc=self.get('Objects\\'+guid+'\\Description','Type')
            try:names=self.children('Objects\\'+guid+'\\Elements')
            except OSError as error:
                if error.winerror!=2:raise
                names=[]
            objects[guid]={'type':desc,'elements':{e:self.get('Objects\\'+guid+'\\Elements\\'+e,'Element') for e in names}}
        return objects
    def __enter__(self):return self
    def __exit__(self,*args):self.check(self.api.ORCloseHive(self.h))

