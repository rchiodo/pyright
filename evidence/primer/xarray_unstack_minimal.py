import numpy as np
import xarray as xr


array = xr.DataArray(np.arange(6).reshape(2, 3), dims=("x", "y"))
result = array.stack(z=("x", "y")).unstack("z")
assert result.dims == array.dims
np.testing.assert_array_equal(result.values, array.values)
