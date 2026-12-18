"""Small FAT16 reader and bounded existing-file writer for private VM images."""
import struct
from pathlib import Path


class FatImage:
    def __init__(self, path):
        self.path = Path(path)
        self.data = bytearray(self.path.read_bytes())
        self.partition = struct.unpack_from('<I', self.data, 454)[0] * 512
        p = self.partition
        self.sector = struct.unpack_from('<H', self.data, p+11)[0]
        self.cluster = self.data[p+13] * self.sector
        reserved = struct.unpack_from('<H', self.data, p+14)[0]
        self.fats = self.data[p+16]
        self.entries = struct.unpack_from('<H', self.data, p+17)[0]
        self.fat_size = struct.unpack_from('<H', self.data, p+22)[0] * self.sector
        self.fat = p + reserved*self.sector
        self.root = self.fat + self.fats*self.fat_size
        self.root_bytes = ((self.entries*32+self.sector-1)//self.sector)*self.sector
        self.clusters = self.root + self.root_bytes
        if self.sector != 512 or not self.entries or not self.fat_size:
            raise ValueError('Expected FAT16 with a fixed root directory')

    def chain(self, start):
        seen = set()
        while 2 <= start < 0xfff8:
            if start in seen:
                raise ValueError('FAT loop')
            seen.add(start)
            yield self.clusters + (start-2)*self.cluster
            start = struct.unpack_from('<H', self.data, self.fat+start*2)[0]

    def list(self, start=0, prefix=''):
        offsets = range(self.root, self.root+self.root_bytes,32) if not start else (
            offset+i for offset in self.chain(start) for i in range(0,self.cluster,32))
        long_names = {}
        for offset in offsets:
            entry = self.data[offset:offset+32]
            if entry[0] == 0:
                break
            if entry[0] == 0xe5:
                long_names.clear()
                continue
            if entry[11] == 15:
                raw = entry[1:11]+entry[14:26]+entry[28:32]
                long_names[entry[0]&31] = raw.decode('utf-16le').split('\x00')[0].rstrip('\uffff')
                continue
            if entry[11]&8:
                long_names.clear()
                continue
            short = entry[:8].decode('ascii').rstrip()
            extension = entry[8:11].decode('ascii').rstrip()
            short += '.'+extension if extension else ''
            name = ''.join(long_names[n] for n in sorted(long_names)) if long_names else short
            long_names.clear()
            if short in ('.','..'):
                continue
            cluster = struct.unpack_from('<H',entry,26)[0]
            size = struct.unpack_from('<I',entry,28)[0]
            path = prefix+'/'+name
            if entry[11]&16:
                yield from self.list(cluster,path)
            else:
                yield {'path':path,'cluster':cluster,'size':size,'entry_offset':offset}

    def find(self, path):
        return next(i for i in self.list() if i['path'].lower() == path.lower())

    def read(self, path):
        entry = self.find(path)
        return b''.join(self.data[p:p+self.cluster] for p in self.chain(entry['cluster']))[:entry['size']]

    def replace(self, path, value):
        entry = self.find(path)
        chain = list(self.chain(entry['cluster']))
        if len(value) > len(chain)*self.cluster:
            raise ValueError('Replacement exceeds existing cluster allocation')
        padded = value.ljust(len(chain)*self.cluster,b'\0')
        for n, offset in enumerate(chain):
            self.data[offset:offset+self.cluster] = padded[n*self.cluster:(n+1)*self.cluster]
        struct.pack_into('<I',self.data,entry['entry_offset']+28,len(value))

    def save_new(self, target):
        with Path(target).open('xb') as f:
            f.write(self.data)


def expand_root_image(image, total_bytes=128*1024*1024, extra_files=None):
    """Rebuild a FAT16 root, preserving MBR/embedded GRUB and all root files."""
    files=[(entry['path'],image.read(entry['path'])) for entry in image.list()]
    for path,data in (extra_files or {}).items():
        if any(existing.lower()==path.lower() for existing,_ in files):
            raise ValueError('Extra file already exists: '+path)
        files.append((path,data))
    if any('/' in path[1:] for path,data in files):
        raise ValueError('Only the known flat helper root is supported')
    if total_bytes not in (128*1024*1024,256*1024*1024):
        raise ValueError('Only the validated 128/256 MiB helper geometries are supported')
    sectors_per_cluster=4 if total_bytes==128*1024*1024 else 8
    cluster_bytes=sectors_per_cluster*512
    out=bytearray(total_bytes)
    out[:image.partition+512]=image.data[:image.partition+512]
    sectors=(total_bytes-image.partition)//512
    struct.pack_into('<I',out,458,sectors)
    out[447:450]=b'\x00\x01\x04'
    last_cylinder=total_bytes//(32*16*512)-1
    out[451:454]=bytes([15,32|((last_cylinder>>8)<<6),last_cylinder&255])
    p=image.partition
    out[p+13]=sectors_per_cluster
    struct.pack_into('<H',out,p+14,1)
    out[p+16]=2
    struct.pack_into('<H',out,p+17,512)
    struct.pack_into('<H',out,p+19,0)
    struct.pack_into('<H',out,p+22,256)
    struct.pack_into('<H',out,p+24,32)
    struct.pack_into('<H',out,p+26,16)
    struct.pack_into('<I',out,p+32,sectors)
    fat=p+512
    fat_size=256*512
    root=fat+fat_size*2
    clusters=root+512*32
    cluster_count=(total_bytes-clusters)//cluster_bytes
    if not 4085<=cluster_count<65525:raise ValueError('Not a valid FAT16 cluster count')
    table=bytearray(fat_size)
    struct.pack_into('<HH',table,0,0xfff8,0xffff)
    cluster=2
    for n,(path,data) in enumerate(files):
        name=path[1:].upper()
        parts=name.rsplit('.',1)
        short=parts[0].ljust(8)+(parts[1].ljust(3) if len(parts)==2 else '   ')
        if len(short)!=11: raise ValueError('Unexpected helper filename')
        entry=root+n*32
        out[entry:entry+11]=short.encode('ascii')
        out[entry+11]=0x20
        struct.pack_into('<H',out,entry+26,cluster)
        struct.pack_into('<I',out,entry+28,len(data))
        count=(len(data)+cluster_bytes-1)//cluster_bytes
        for i in range(count):
            struct.pack_into('<H',table,(cluster+i)*2,cluster+i+1 if i+1<count else 0xffff)
        offset=clusters+(cluster-2)*cluster_bytes
        out[offset:offset+len(data)]=data
        cluster+=count
    out[fat:fat+fat_size]=table
    out[fat+fat_size:fat+fat_size*2]=table
    image.data=out


if __name__ == '__main__':
    import sys
    image = FatImage(sys.argv[1])
    if len(sys.argv) > 2:
        print(image.read(sys.argv[2]).decode('utf-8',errors='replace'))
    else:
        for i in image.list():
            print(i['path'],i['size'])
