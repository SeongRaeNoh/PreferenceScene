from ..core import shapes as _shapes

globals().update({k: v for k, v in vars(_shapes).items() if not k.startswith("__")})
