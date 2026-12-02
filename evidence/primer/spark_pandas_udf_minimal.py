import pandas as pd
from pyspark.sql import functions as sf
from pyspark.sql.functions import pandas_udf
from pyspark.sql.types import IntegerType


@pandas_udf(IntegerType())
def plus_one(s: pd.Series) -> pd.Series:
    return s + 1


valid = sf.transform("values", lambda x: x * 2)
invalid = sf.transform("values", lambda x: pd.Series([1]))
changed = sf.transform("values", lambda x: plus_one(x) * 2)
reveal_type(plus_one(pd.Series([1])) * 2)
