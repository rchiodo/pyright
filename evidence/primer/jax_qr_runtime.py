import json
import os
import sys
from pathlib import Path

import jax
import jax.numpy as jnp
import jaxlib
import ml_dtypes
import numpy as np
import scipy
from jax.scipy.linalg import qr, qr_multiply

from jax_qr_overlap_controls import safe, unsafe_consumer


assert Path(jax.__file__).resolve().as_posix().lower().startswith(
    "q:/src/primer-cmp/base/projects/jax/"
)
a = jnp.array([[2.0, 1.0], [1.0, 3.0]], dtype=jnp.float32)
c = jnp.array([[1.0, 2.0], [3.0, 4.0]], dtype=jnp.float32)
observations = []


def describe(label, result):
    assert isinstance(result, tuple) and all(isinstance(x, jax.Array) for x in result)
    observations.append({"case": label, "length": len(result), "shapes": [list(x.shape) for x in result]})


for mode in ("full", "economic", "r"):
    for pivot_label, kwargs in (("omitted", {}), ("false", {"pivoting": False}), ("true", {"pivoting": True})):
        pivot = kwargs.get("pivoting", False)
        result = qr(a, mode=mode, **kwargs)
        assert len(result) == (1 if mode == "r" else 2) + int(pivot)
        describe(f"qr-{mode}-{pivot_label}", result)
        if mode != "r":
            q, r, *p = result
            expected = a[:, p[0]] if pivot else a
            np.testing.assert_allclose(np.asarray(q @ r), np.asarray(expected), rtol=2e-6, atol=2e-6)

default_qr = qr(a)
assert len(default_qr) == 2
describe("qr-default-mode-and-pivot", default_qr)
positional_qr = qr(a, False, None, "r", True)
assert len(positional_qr) == 2
describe("qr-positional-mode-and-pivot", positional_qr)

for mode in ("left", "right"):
    for pivot_label, kwargs in (("omitted", {}), ("false", {"pivoting": False}), ("true", {"pivoting": True})):
        pivot = kwargs.get("pivoting", False)
        result = qr_multiply(a, c, mode=mode, **kwargs)
        assert len(result) == 2 + int(pivot)
        describe(f"qr-multiply-{mode}-{pivot_label}", result)
        product, r, *p = result
        q_expected, r_expected, *p_expected = qr(a, mode="economic", pivoting=pivot)
        product_expected = q_expected @ c if mode == "left" else c @ q_expected
        np.testing.assert_allclose(np.asarray(product), np.asarray(product_expected), rtol=2e-6, atol=2e-6)
        np.testing.assert_allclose(np.asarray(r), np.asarray(r_expected), rtol=2e-6, atol=2e-6)
        if pivot:
            np.testing.assert_array_equal(np.asarray(p[0]), np.asarray(p_expected[0]))

for name, call in (
    ("qr-invalid-mode", lambda: qr(a, mode="not-a-mode")),
    ("qr-multiply-invalid-mode", lambda: qr_multiply(a, c, mode="not-a-mode")),
):
    try:
        call()
    except ValueError as exc:
        observations.append({"case": name, "exception": type(exc).__name__, "message": str(exc)})
    else:
        raise AssertionError(f"{name} unexpectedly succeeded")

assert safe(1) == 1 and safe(1, pivoting=False) == 1 and safe(1, pivoting=True) == "pivoted"
try:
    unsafe_consumer(1)
except TypeError as exc:
    observations.append({"case": "unsafe-consumer", "exception": type(exc).__name__, "message": str(exc)})
else:
    raise AssertionError("unsafe overload consumer unexpectedly succeeded")

result = {
    "python": sys.version,
    "command": [sys.executable, "-B", str(Path(__file__).resolve())],
    "environment": {"PYTHONPATH": os.environ["PYTHONPATH"], "JAX_PLATFORMS": os.environ["JAX_PLATFORMS"]},
    "jax": jax.__version__,
    "jax_file": jax.__file__,
    "jaxlib": jaxlib.__version__,
    "numpy": np.__version__,
    "scipy": scipy.__version__,
    "ml_dtypes": ml_dtypes.__version__,
    "backend": jax.default_backend(),
    "observations": observations,
    "limitations": "Pinned JAX source and a session-local runtime backend, not the Python 3.11 primer venv; "
                   "selected constructed arrays, not the original pytest suite.",
}
Path(__file__).with_name("jax-qr-overload-runtime.json").write_text(
    json.dumps(result, indent=2), encoding="utf-8"
)
print(f"Verified {len(observations)} JAX and negative-control cases on {jax.default_backend()}.")
