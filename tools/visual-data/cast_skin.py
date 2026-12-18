"""Author one seamless tangent-space skin detail tile in Blender."""
from pathlib import Path
import bpy
import numpy as np

size = 256
rng = np.random.default_rng(713)
freq = np.fft.fftfreq(size)
radius = np.hypot(freq[:, None], freq[None, :])


def noise(width):
    field = np.fft.fft2(rng.standard_normal((size, size)))
    result = np.fft.ifft2(field * np.exp(-2 * (np.pi * width * radius)**2)).real
    return result / result.std()


# Shallow depressions and broader skin grain. Periodic differences ensure
# tangent continuity when repeating the tile over the character UVs.
height = .16*noise(2.5) - .24*np.maximum(0, noise(1.15)-.75)**1.3
dy, dx = [(np.roll(height,1,a)-np.roll(height,-1,a))*.5 for a in (0,1)]
normal = np.stack((dx,dy,np.ones_like(dx)),axis=2)
normal /= np.linalg.norm(normal,axis=2,keepdims=True)
pixels = np.ones((size,size,4),dtype=np.float32)
pixels[:,:,:3] = normal*.5+.5
im = bpy.data.images.new('NWE skin relief',width=size,height=size,alpha=False)
try:
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.filepath_raw = str(Path(__file__).resolve().parents[2]/'apps/world-viewer/public/assets/pedestrians/skin-detail.png')
    im.file_format = 'PNG'
    im.save()
finally:
    bpy.data.images.remove(im)
