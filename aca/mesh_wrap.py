"""Fixed two-step AC25 inverse for a GLB with embedded compressed images.

The directory itself and all bytes outside arrays survive in the intermediate.
No path, URI, or uncompressed image data is consumed by either decoder.
"""

from . import deflate, mesh
from .core import require

MAX_GROUP = mesh.MAX_GROUP


def _bound(size):
    return min(mesh.limit(size), deflate.MAX_GROUP)


def limit(size):
    return min(deflate.MAX_LAYOUT, 4 + deflate.limit(_bound(size)))


def transform(body, size, kernels):
    if len(body) > _bound(size):
        return
    trial = deflate.transform(body, kernels)
    if not trial:
        return
    payload, stats = trial
    if len(payload) + 4 > limit(size):
        return
    return mesh.U32.pack(len(body)) + payload, stats


def inverse(data, size, kernels=None):
    require(
        1 <= size <= MAX_GROUP and 4 < len(data) <= limit(size), "Invalid composite geometry size"
    )
    n = mesh.U32.unpack_from(data)[0]
    require(4 <= n <= _bound(size) and len(data) - 4 <= deflate.limit(n), "Invalid geometry layer")
    body = deflate.inverse(data[4:], n, kernels)
    return mesh.inverse(body, size, kernels)
