"""Live regression: terrain must stay at the same coordinates across CTX LODs."""
import argparse
import io
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

import numpy as np
from PIL import Image


def run(url):
    def image(key):
        with urlopen(f"{url}/api/atlas/tiles/ctx-global/{key}?fallback=true",timeout=45) as response:
            return Image.open(io.BytesIO(response.read())).convert("L")

    # Includes the latest reported region near 44 W, 5.4 N.
    for z,y,x in [(9,187,235),(8,115,470),(7,60,96),(6,22,31)]:
        keys=[f"{z}/{y}/{x}",*[f"{z+1}/{y*2+dy}/{x*2+dx}" for dy in range(2) for dx in range(2)]]
        with ThreadPoolExecutor(max_workers=4) as pool:
            parent,*children=pool.map(image,keys)
        parent=parent.resize((512,512),Image.Resampling.BILINEAR)
        assert len({child.tobytes() for child in children})==4,"Repeated terrain at distinct coordinates"
        for index,child in enumerate(children):
            dx,dy=index%2,index//2
            expected=parent.crop((dx*256,dy*256,(dx+1)*256,(dy+1)*256))
            actual=child.resize((256,256),Image.Resampling.BOX)
            # Contrast/encoding differ between LODs; compare spatial structure.
            correlation=float(np.corrcoef(np.asarray(expected).ravel(),np.asarray(actual).ravel())[0,1])
            assert correlation>.7,f"{keys[index+1]} disagrees with its geographic parent: {correlation}"
            print(f"PASS {keys[index+1]}: parent/child terrain correlation {correlation:.4f}")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:8003")
    run(parser.parse_args().url)
