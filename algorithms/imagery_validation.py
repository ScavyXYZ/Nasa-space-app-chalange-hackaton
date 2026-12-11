"""Do not cache/serve an image merely because its HTTP header says image/*."""
import io
import struct
import hashlib
from PIL import Image


# Confirmed 2026-11-15: CTX level 8, rows 92..94, columns 116..118
# return different PNG encodings of exactly this SAME detailed crater image.
# Reject this ambiguous upstream response rather than inventing its location.
BAD_CTX_PIXEL_HASHES={"95a2493faaca6595906ea74317987a1c02bd81fc3845038578d5308a7bc0b12d"}


def matches_parent(content,parent,x,y):
    """Reject misplaced terrain, comparing structure rather than PNG bytes."""
    import numpy as np
    with Image.open(io.BytesIO(parent)) as image:
        w,h=image.size
        reference=image.convert("L").crop((x%2*w/2,y%2*h/2,(x%2+1)*w/2,(y%2+1)*h/2))
        a=np.asarray(reference.resize((32,32),Image.Resampling.BOX),dtype=float).ravel()
    with Image.open(io.BytesIO(content)) as image:
        b=np.asarray(image.convert("L").resize((32,32),Image.Resampling.BOX),dtype=float).ravel()
    a-=a.mean();b-=b.mean()
    norm=float(np.linalg.norm(a)*np.linalg.norm(b))
    # Featureless imagery cannot establish a geographic match.
    return norm>1 and float(a@b)/norm>=.7


def valid_tile(content, size, layer=None):
    try:
        with Image.open(io.BytesIO(content), formats=["PNG","JPEG"]) as image:
            if image.size != (size,size):
                return False
            image.verify()
        # verify checks PNG structure/CRC; load checks the compressed pixels.
        with Image.open(io.BytesIO(content), formats=["PNG","JPEG"]) as image:
            image.load()
            if layer=="ctx-global" and hashlib.sha256(image.convert("RGB").tobytes()).hexdigest() in BAD_CTX_PIXEL_HASHES:
                return False
        return True
    except (OSError,ValueError,SyntaxError,struct.error,Image.DecompressionBombError):
        return False
