"""The delta must reject wrong inputs before creating any output directory."""
from common import *
import tempfile, shutil
import apply_patch

def main():
    patch=ROOT/'Windows7-486-r1-development.w7p'
    with tempfile.TemporaryDirectory(prefix='w7486-rejection-') as tmp:
        root=Path(tmp);source=root/'inputs';source.mkdir()
        raw=bytearray(pinned('ntoskrnl.exe'));raw[-1]^=1
        (source/'ntoskrnl.exe').write_bytes(raw)
        try: apply_patch.apply(patch,source,root/'wrong-output')
        except ValueError as err: assert 'Unsupported source' in str(err)
        else: raise AssertionError('Unrecognized source accepted')
        assert not (root/'wrong-output').exists()
        output=root/'existing';output.mkdir();marker=output/'keep.txt';marker.write_text('unchanged')
        try: apply_patch.apply(patch,SOURCES,output)
        except FileExistsError: pass
        else: raise AssertionError('Existing output accepted')
        assert marker.read_text()=='unchanged' and list(output.iterdir())==[marker]
    report('package-rejection-tests.json',{'generated_utc':now(),'status':'pass',
        'wrong_source_rejected_before_output_creation':True,'existing_output_preserved':True})
    print('Patch rejects unsupported source and preserves existing output.')

if __name__=='__main__':main()
