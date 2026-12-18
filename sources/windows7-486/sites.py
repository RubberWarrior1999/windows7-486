"""Pinned Windows 7 NTDLL CX8 inventory for independent native execution tests."""
from common import *
import pefile

def sites():
    raw=pinned('ntdll.dll');pe=pefile.PE(data=raw)
    source=json.loads((REPORTS/'isa-audit.json').read_text())['components']['ntdll.dll']
    assert source['source_sha256']==sha(raw)
    forms={'f00fc70e':'esi','f00fc70f':'edi','f00fc74d00':'ebp'}
    result={}
    for hit in source['sites']:
        if hit['category']!='cmpxchg8b': continue
        assert hit['bytes'] in forms and pe.get_data(hit['rva'],len(bytes.fromhex(hit['bytes']))).hex()==hit['bytes']
        result[hit['rva']]={'bytes':hit['bytes'],'operand_register':forms[hit['bytes']],
            'length':len(bytes.fromhex(hit['bytes']))}
    assert len(result)==54
    return result
